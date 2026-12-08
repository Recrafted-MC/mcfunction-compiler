package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.DataCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.NbtPathArgument;
import net.minecraft.commands.arguments.NbtPathArgument.NbtPath;
import net.minecraft.commands.arguments.NbtTagArgument;
import net.minecraft.commands.arguments.CompoundTagArgument;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.ArgProvider;
import net.minecraft.server.commands.data.DataAccessor;
import net.minecraft.server.commands.data.DataCommands;
import net.fabricmc.loader.api.FabricLoader;
import java.util.List;
import java.util.Collections;
import java.util.concurrent.atomic.LongAdder;

/** IR073: bind only immutable parsed operation descriptors. Live native
 * providers and native NbtPath own snapshots, copies, resolution and writes. */
final class DataTerminal implements Command<CommandSourceStack> {
    private static final boolean REQUESTED=TypedCompilerConfiguration.flag("FC_TYPED_IR_DATA_TERMINALS");
    // Bellows wraps native DataCommands invocation sites. Do not bypass them,
    // including when its mutable runtime switches currently disable filtering.
    private static final boolean BELLOWS=FabricLoader.getInstance().isModLoaded("bellows");
    private static final boolean RESEARCH_BYPASS=Boolean.parseBoolean(System.getenv("FC_RESEARCH_ALLOW_BELLOWS_DATA_BYPASS"));
    private static final boolean ENABLED=REQUESTED && (!BELLOWS || RESEARCH_BYPASS);
    static String compatibilitySummary(){
        return " typed_data_requested="+REQUESTED+" typed_data_enabled="+ENABLED
            +" typed_data_bellows_present="+BELLOWS+" typed_data_research_bypass="+RESEARCH_BYPASS;
    }
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(),ENTERED=new LongAdder(),FALLBACKS=new LongAdder(),
        QUEUED=new LongAdder(),SKIPPED=new LongAdder(),LEAF=new LongAdder(),SUCCESS=new LongAdder(),ERRORS=new LongAdder(),
        SET=new LongAdder(),INSERT=new LongAdder(),REMOVE=new LongAdder(),MERGE=new LongAdder(),GET=new LongAdder(),
        FROM=new LongAdder(),VALUE=new LongAdder(),TARGETS=new LongAdder(),SOURCES=new LongAdder(),WRITES=new LongAdder(),
        CHANGES=new LongAdder(),QUERIES=new LongAdder(),NO_CHANGE=new LongAdder();
    enum Kind { SET, INSERT, REMOVE, MERGE_PATH, MERGE_ROOT, GET_ROOT, GET_PATH, GET_SCALED }
    record Lowered(CommandContext<CommandSourceStack> context,Kind kind) {}
    private final Kind kind;
    private final ArgProvider<DataAccessor> target,source;
    private final NbtPath path,sourcePath;
    private final Tag value;
    private final int index;
    private final double scale;
    private DataTerminal(Kind kind,ArgProvider<DataAccessor> target,ArgProvider<DataAccessor> source,
                         NbtPath path,NbtPath sourcePath,Tag value,int index,double scale) {
        this.kind=kind;this.target=target;this.source=source;this.path=path;
        this.sourcePath=sourcePath;this.value=value;this.index=index;this.scale=scale;
    }
    private static ArgProvider<DataAccessor> provider(String name,boolean source) {
        int i=switch(name){case "entity"->0;case "block"->1;case "storage"->2;default->-1;};
        if(i<0)return null;
        return (source?DataCommands.SOURCE_PROVIDERS:DataCommands.TARGET_PROVIDERS).get(i);
    }
    private static boolean argument(CommandContext<CommandSourceStack> c,int i,Class<?> type){
        return c.getNodes().get(i).getNode() instanceof ArgumentCommandNode<?,?> a && a.getType().getClass()==type;
    }
    private static boolean providerArgument(CommandContext<CommandSourceStack> c,int i,String name){
        return switch(name){
            case "entity"->argument(c,i,net.minecraft.commands.arguments.EntityArgument.class);
            case "block"->argument(c,i,net.minecraft.commands.arguments.coordinates.BlockPosArgument.class);
            case "storage"->argument(c,i,net.minecraft.commands.arguments.IdentifierArgument.class);
            default->false;
        };
    }
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan,Identifier owner) {
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var c=plan.terminal();
        var callback=c.getCommand();
        if(callback==null || !callback.getClass().isSynthetic() || callback.getClass().getNestHost()!=DataCommands.class)return null;
        var n=ScoreAddPrototype.nodeNames(c);
        if(n.size()<4 || !n.getFirst().equals("data") || !n.get(3).equals("target"))return null;
        var target=provider(n.get(2),false);
        if(target==null || !providerArgument(c,3,n.get(2)))return null;
        Kind kind;
        ArgProvider<DataAccessor> source=null;
        NbtPath path=null,sourcePath=null;
        Tag value=null;
        int index=0;
        double scale=0;
        try {
            switch(n.get(1)){
                case "get":
                    if(n.size()==4)kind=Kind.GET_ROOT;
                    else if(n.size()>=5 && n.get(4).equals("path") && argument(c,4,NbtPathArgument.class)){
                        path=c.getArgument("path",NbtPath.class);
                        if(n.size()==5)kind=Kind.GET_PATH;
                        else if(n.size()==6 && n.get(5).equals("scale") && argument(c,5,com.mojang.brigadier.arguments.DoubleArgumentType.class)){
                            kind=Kind.GET_SCALED;scale=c.getArgument("scale",Double.class);
                        }else return null;
                    }else return null;
                    break;
                case "remove":
                    if(n.size()!=5 || !n.get(4).equals("path") || !argument(c,4,NbtPathArgument.class))return null;
                    kind=Kind.REMOVE;path=c.getArgument("path",NbtPath.class);break;
                case "merge":
                    if(n.size()!=5 || !n.get(4).equals("nbt") || !argument(c,4,CompoundTagArgument.class))return null;
                    kind=Kind.MERGE_ROOT;value=c.getArgument("nbt",CompoundTag.class);break;
                case "modify":
                    if(n.size()<8 || !n.get(4).equals("targetPath") || !argument(c,4,NbtPathArgument.class))return null;
                    path=c.getArgument("targetPath",NbtPath.class);
                    int pos=6;
                    switch(n.get(5)){
                        case "set":kind=Kind.SET;break;
                        case "append":kind=Kind.INSERT;index=-1;break;
                        case "prepend":kind=Kind.INSERT;index=0;break;
                        case "insert":
                            if(n.size()<9 || !n.get(6).equals("index") || !argument(c,6,com.mojang.brigadier.arguments.IntegerArgumentType.class))return null;
                            kind=Kind.INSERT;index=c.getArgument("index",Integer.class);pos++;break;
                        case "merge":kind=Kind.MERGE_PATH;break;
                        default:return null;
                    }
                    if(n.subList(pos,n.size()).equals(List.of("value","value")) && argument(c,pos+1,NbtTagArgument.class)){
                        // Never expose our stored literal to any mutation.
                        // Native path insertion/set copy the input; keep the
                        // exact original parsed operand and native copy policy.
                        value=c.getArgument("value",Tag.class);
                    }else if(n.size()>=pos+3 && n.get(pos).equals("from") && n.get(pos+2).equals("source")){
                        source=provider(n.get(pos+1),true);
                        if(source==null || !providerArgument(c,pos+2,n.get(pos+1)))return null;
                        if(n.size()==pos+4 && n.get(pos+3).equals("sourcePath") && argument(c,pos+3,NbtPathArgument.class))
                            sourcePath=c.getArgument("sourcePath",NbtPath.class);
                        else if(n.size()!=pos+3)return null;
                    }else return null; // string/loot and future providers remain native
                    break;
                default:return null;
            }
        }catch(IllegalArgumentException invalid){return null;}
        var copy=plan.detachedTerminal();
        ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(
            new DataTerminal(kind,target,source,path,sourcePath,value,index,scale));
        if(DIAGNOSTICS)LOWERED.increment();
        return new Lowered(copy,kind);
    }
    static CompositionalCommandPlan.Plan lowerBare(ParsedCommandPlan plan,Identifier owner){
        if(!plan.stages().isEmpty())return null;
        var leaf=lower(plan,owner);if(leaf==null)return null;
        return new CompositionalCommandPlan.Plan(plan,List.of(),plan.terminalChain(),ChainModifiers.DEFAULT,
            new ExecuteCommand<>(plan.input(),ChainModifiers.DEFAULT,leaf.context()),null,0,null,null,
            true,null,false,null,null,null,null,leaf.kind());
    }
    @Override public int run(CommandContext<CommandSourceStack> c) throws CommandSyntaxException {
        if(DIAGNOSTICS){
            LEAF.increment();
            switch(kind){case SET->SET.increment();case INSERT->INSERT.increment();case REMOVE->REMOVE.increment();
                case MERGE_ROOT,MERGE_PATH->MERGE.increment();case GET_ROOT,GET_PATH,GET_SCALED->GET.increment();}
        }
        try{int result=execute(c);if(DIAGNOSTICS)SUCCESS.increment();return result;}
        catch(CommandSyntaxException error){if(DIAGNOSTICS)ERRORS.increment();throw error;}
    }
    private int execute(CommandContext<CommandSourceStack> c) throws CommandSyntaxException {
        List<Tag> inputs=null;
        // Exact native modify-from order: resolve/read source before target.
        if(source!=null){
            if(DIAGNOSTICS){FROM.increment();SOURCES.increment();}
            var snapshot=source.access(c).getData();
            inputs=sourcePath==null?Collections.singletonList(snapshot):sourcePath.get(snapshot);
        }else if(value!=null && kind!=Kind.MERGE_ROOT){
            if(DIAGNOSTICS)VALUE.increment();
            inputs=Collections.singletonList(value);
        }
        if(DIAGNOSTICS)TARGETS.increment();
        var accessor=target.access(c);
        var stack=c.getSource();
        switch(kind){
            case GET_ROOT:{int result=DataCommandAccessor.functionCompiler$get(stack,accessor);if(DIAGNOSTICS)QUERIES.increment();return result;}
            case GET_PATH:{int result=DataCommandAccessor.functionCompiler$getPath(stack,accessor,path);if(DIAGNOSTICS)QUERIES.increment();return result;}
            case GET_SCALED:{int result=DataCommandAccessor.functionCompiler$getNumeric(stack,accessor,path,scale);if(DIAGNOSTICS)QUERIES.increment();return result;}
            case MERGE_ROOT:{
                int result=DataCommandAccessor.functionCompiler$merge(stack,accessor,(CompoundTag)value);
                if(DIAGNOSTICS){WRITES.increment();CHANGES.add(result);}return result;
            }
            default:break;
        }
        var data=accessor.getData();
        int changed=switch(kind){
            case SET->path.set(data,inputs.getLast());
            case INSERT->path.insert(index,data,inputs);
            case REMOVE->path.remove(data);
            case MERGE_PATH->mergePath(data,inputs);
            default->throw new AssertionError(kind);
        };
        if(changed==0){if(DIAGNOSTICS)NO_CHANGE.increment();throw DataCommandAccessor.functionCompiler$unchanged().create();}
        accessor.setData(data);
        if(DIAGNOSTICS){WRITES.increment();CHANGES.add(changed);}
        stack.sendSuccess(accessor::getModifiedSuccess,true);
        return changed;
    }
    private int mergePath(CompoundTag data,List<Tag> inputs) throws CommandSyntaxException {
        // Exact native path merge: build combined source, reject depth/type,
        // get/create destinations and count only changed compounds.
        var combined=new CompoundTag();
        for(Tag input:inputs){
            if(NbtPath.isTooDeep(input,0))throw NbtPathArgument.ERROR_DATA_TOO_DEEP.create();
            if(!(input instanceof CompoundTag compound))throw DataCommandAccessor.functionCompiler$expectedObject().create(input);
            combined.merge(compound);
        }
        int changed=0;
        for(Tag selected:path.getOrCreate(data,CompoundTag::new)){
            if(!(selected instanceof CompoundTag compound))throw DataCommandAccessor.functionCompiler$expectedObject().create(selected);
            var before=compound.copy();compound.merge(combined);
            if(!before.equals(compound))changed++;
        }
        return changed;
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir073_lowered="+LOWERED.sum()+" ir073_entered="+ENTERED.sum()+" ir073_fallbacks="+FALLBACKS.sum()
            +" ir073_queued="+QUEUED.sum()+" ir073_skipped="+SKIPPED.sum()+" ir073_leaf="+LEAF.sum()
            +" ir073_success="+SUCCESS.sum()+" ir073_errors="+ERRORS.sum()+" ir073_set="+SET.sum()
            +" ir073_insert="+INSERT.sum()+" ir073_remove="+REMOVE.sum()+" ir073_merge="+MERGE.sum()+" ir073_get="+GET.sum()
            +" ir073_from="+FROM.sum()+" ir073_value="+VALUE.sum()+" ir073_targets="+TARGETS.sum()+" ir073_sources="+SOURCES.sum()
            +" ir073_writes="+WRITES.sum()+" ir073_changes="+CHANGES.sum()+" ir073_queries="+QUERIES.sum()+" ir073_no_change="+NO_CHANGE.sum();
    }
}
