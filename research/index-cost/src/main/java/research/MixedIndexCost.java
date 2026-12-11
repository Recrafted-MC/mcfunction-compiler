package research;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jol.info.GraphLayout;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations=3,time=300,timeUnit=TimeUnit.MILLISECONDS)
@Measurement(iterations=5,time=300,timeUnit=TimeUnit.MILLISECONDS)
@Fork(3)
@State(Scope.Thread)
public class MixedIndexCost {
    @Param({"N","T0","G0","T1","T1A","G1","G1A","S4","S2","S1","S4A","S2A","S1A"}) public String structure;
    @Param({"sparse16","sparse64","low256","dense1024","dense4096","rareWide","absentTag","absentType"}) public String scenario;
    @Param({"queryHeavy","balanced","mutationHeavy","noQuery"}) public String workload;
    static final int OPS=256, SECTIONS=4, TYPES=128, TAGS=4;
    static final class E {
        final int id,type; int tags; boolean live=true; double x,y,z;
        E(int id,int type,int tags,double x,double y,double z){this.id=id;this.type=type;this.tags=tags;this.x=x;this.y=y;this.z=z;}
        E copy(){E e=new E(id,type,tags,x,y,z);e.live=live;return e;}
        int section(){return (int)x/16;}
    }
    interface Posting {
        void add(E e); void remove(E e); Iterable<E> entries(); boolean empty();
    }
    static final class TreePosting implements Posting {
        final TreeMap<Integer,E> map=new TreeMap<>();
        public void add(E e){if(map.put(e.id,e)!=null)throw new AssertionError("duplicate");}
        public void remove(E e){if(map.remove(e.id)!=e)throw new AssertionError("missing");}
        public Iterable<E> entries(){return map.values();}
        public boolean empty(){return map.isEmpty();}
    }
    static final class ArrayPosting implements Posting {
        final ArrayList<E> list=new ArrayList<>();
        int search(int id){int l=0,r=list.size();while(l<r){int m=(l+r)>>>1;if(list.get(m).id<id)l=m+1;else r=m;}return l;}
        public void add(E e){int i=search(e.id);if(i<list.size()&&list.get(i).id==e.id)throw new AssertionError("duplicate");list.add(i,e);}
        public void remove(E e){int i=search(e.id);if(i>=list.size()||list.get(i)!=e)throw new AssertionError("missing");list.remove(i);}
        public Iterable<E> entries(){return list;}
        public boolean empty(){return list.isEmpty();}
    }
    static final class Section {
        final ArrayPosting base=new ArrayPosting();
        final Map<Integer,Integer> counts;
        final Map<Integer,Posting> posts;
        Section(String kind){counts=kind.equals("T0")||kind.equals("G0")?new HashMap<>():null;posts=kind.startsWith("T1")||kind.startsWith("G1")||kind.startsWith("S")?new HashMap<>():null;}
    }
    record Q(int type,int tag,double x,double y,double z,double r,int limit){}
    record Op(int kind,int id,int tag,double x,Q query){}
    static final class Model {
        final String kind; final int cell; final boolean array;
        final E[] entities; final Section[] sections=new Section[SECTIONS];
        final int[] result;
        Model(String kind,E[] initial){
            this.kind=kind;array=kind.endsWith("A");cell=kind.startsWith("S")?Integer.parseInt(kind.substring(1,2)):0;
            entities=new E[initial.length];result=new int[initial.length];
            for(int s=0;s<SECTIONS;s++)sections[s]=new Section(kind);
            for(E e:initial){E c=e.copy();entities[c.id]=c;if(c.live)add(c);}
        }
        int cellKey(E e){return key((int)(e.x%16)/cell,(int)e.y/cell,(int)e.z/cell);}
        int key(int x,int y,int z){return (x*16+y)*16+z;}
        void count(Section s,int k,int d){int v=s.counts.getOrDefault(k,0)+d;if(v<0)throw new AssertionError("negative count");if(v==0)s.counts.remove(k);else s.counts.put(k,v);}
        void post(Section s,int k,E e,boolean add){
            if(add)s.posts.computeIfAbsent(k,ignored->array?new ArrayPosting():new TreePosting()).add(e);
            else{Posting p=s.posts.get(k);if(p==null)throw new AssertionError("missing key");p.remove(e);if(p.empty())s.posts.remove(k);}
        }
        void aux(E e,boolean add){
            Section s=sections[e.section()];int d=add?1:-1;
            if(kind.equals("T0"))count(s,e.type,d);
            if(kind.startsWith("T1"))post(s,e.type,e,add);
            if(kind.equals("G0")||kind.startsWith("G1"))for(int t=0;t<TAGS;t++)if((e.tags&(1<<t))!=0){
                if(kind.equals("G0"))count(s,t,d);else post(s,t,e,add);
            }
            if(cell>0)post(s,cellKey(e),e,add);
        }
        void add(E e){sections[e.section()].base.add(e);aux(e,true);}
        void remove(E e){aux(e,false);sections[e.section()].base.remove(e);}
        void apply(Op op){
            E e=entities[op.id];
            switch(op.kind){
                case 1 -> {if(e.live){if(kind.equals("G0")||kind.startsWith("G1")){
                    Section s=sections[e.section()];boolean add=(e.tags&(1<<op.tag))==0;
                    if(kind.equals("G0"))count(s,op.tag,add?1:-1);else post(s,op.tag,e,add);
                }e.tags^=1<<op.tag;}}
                case 2 -> {if(e.live){int old=e.section();int next=(int)op.x/16;
                    if(old!=next){remove(e);e.x=op.x;add(e);}
                    else if(cell>0&&(int)(e.x%16)/cell!=(int)(op.x%16)/cell){aux(e,false);e.x=op.x;aux(e,true);}
                    else e.x=op.x;}}
                case 3 -> {if(e.live){remove(e);e.live=false;}else{e.live=true;add(e);}}
                default -> throw new AssertionError("bad op");
            }
        }
        boolean match(E e,Q q){return e.type==q.type&&(e.tags&(1<<q.tag))!=0&&Math.abs(e.x-q.x)<=q.r&&Math.abs(e.y-q.y)<=q.r&&Math.abs(e.z-q.z)<=q.r;}
        int scan(Iterable<E> entries,Q q,int n){for(E e:entries)if(match(e,q)){result[n++]=e.id;if(q.limit==1)break;}return n;}
        int query(Q q){
            int n=0,lo=Math.max(0,(int)Math.floor((q.x-q.r)/16)),hi=Math.min(SECTIONS-1,(int)Math.floor((q.x+q.r)/16));
            for(int i=lo;i<=hi;i++){
                Section s=sections[i];
                if(kind.equals("T0")&&!s.counts.containsKey(q.type)||kind.equals("G0")&&!s.counts.containsKey(q.tag))continue;
                if(cell>0){
                    int start=n;
                    for(int a=Math.max(0,(int)Math.floor((q.x-q.r-i*16)/cell));a<=Math.min(15/cell,(int)Math.floor((q.x+q.r-i*16)/cell));a++)
                    for(int b=Math.max(0,(int)Math.floor((q.y-q.r)/cell));b<=Math.min(15/cell,(int)Math.floor((q.y+q.r)/cell));b++)
                    for(int c=Math.max(0,(int)Math.floor((q.z-q.r)/cell));c<=Math.min(15/cell,(int)Math.floor((q.z+q.r)/cell));c++){
                        Posting p=s.posts.get(key(a,b,c));if(p==null)continue;
                        n=scan(p.entries(),q,n);
                    }
                    Arrays.sort(result,start,n);
                    if(q.limit==1&&n>start)return start+1;
                }else{
                    Posting p=kind.startsWith("T1")?s.posts.get(q.type):kind.startsWith("G1")?s.posts.get(q.tag):s.base;
                    if(p!=null)n=scan(p.entries(),q,n);
                    if(q.limit==1&&n>0)return n;
                }
            }
            return n;
        }
        long digest(Q q){int n=query(q);long h=n;for(int i=0;i<n;i++)h=h*31+result[i];return h;}
    }
    Model model; Op[] trace;
    static int density(String s){return switch(s){case "sparse16"->16;case "sparse64"->64;case "low256","absentTag","absentType"->256;case "dense4096"->4096;default->1024;};}
    @Setup(Level.Trial) public void setup(){
        Random rng=new Random(782);int d=density(scenario);E[] initial=new E[d*SECTIONS];
        int prevalence=switch(scenario){case "absentTag"->0;case "rareWide"->1;case "sparse16"->10;case "sparse64"->50;default->100;};
        for(int i=0;i<initial.length;i++){
            int s=i/d;double x=rng.nextDouble()*16,y=rng.nextDouble()*16,z=rng.nextDouble()*16;
            if(scenario.startsWith("dense")){x=Math.floor(x)+0.5;y=Math.floor(y)+0.5;z=Math.floor(z)+0.5;}
            if(scenario.equals("low256")){x=4+x/4;y=4+y/4;z=4+z/4;}
            int tags=(rng.nextInt(100)<prevalence?1:0)|(rng.nextInt(8)<<1);
            initial[i]=new E(i,i%10==0?1+i%126:0,tags,s*16+x,y,z);
        }
        trace=new Op[OPS];int qCount=switch(workload){case "queryHeavy"->230;case "balanced"->128;case "mutationHeavy"->26;case "noQuery"->0;default->throw new AssertionError();};
        ArrayList<Integer> kinds=new ArrayList<>();for(int i=0;i<OPS;i++)kinds.add(i<qCount?0:1+(i-qCount)%3);Collections.shuffle(kinds,rng);
        for(int i=0;i<OPS;i++){
            int id=rng.nextInt(initial.length),kind=kinds.get(i);E e=initial[id];
            double r=scenario.equals("rareWide")?8:new double[]{0.1,0.1,0.1,1,3,8,16}[i%7];
            Q q=new Q(scenario.equals("absentType")?127:0,0,e.x,e.y,e.z,r,i%4==0?0:1);
            // Movement destinations include small local displacement, larger same-section and cross-section jumps.
            double x=switch(i%3){case 0->Math.min(63.999,Math.max(0,e.x+0.125));case 1->e.section()*16+15.999-e.x%16;default->(e.x+16)%64;};
            int tag=scenario.equals("absentTag")?1+rng.nextInt(3):rng.nextInt(TAGS);
            trace[i]=new Op(kind,id,tag,x,q);
        }
        model=new Model(structure,initial);Model reference=new Model("N",initial);
        // Independent entity objects and exact result identity/order, before and after every operation.
        for(int pass=0;pass<3;pass++)for(Op op:trace){
            if(op.kind!=0){model.apply(op);reference.apply(op);}
            verify(model,reference,op.query);
            verify(model,reference,new Q(op.query.type,op.query.tag,op.query.x,op.query.y,op.query.z,op.query.r,0));
            for(int id:new int[]{op.id,0}){
                E a=model.entities[id],b=reference.entities[id];
                if(a==b||a.live!=b.live||a.tags!=b.tags||a.x!=b.x)throw new AssertionError("state mismatch");
            }
        }
        model=new Model(structure,initial);
    }
    static void verify(Model a,Model b,Q q){int na=a.query(q),nb=b.query(q);if(na!=nb||!Arrays.equals(a.result,0,na,b.result,0,nb))throw new AssertionError("ordered result mismatch "+a.kind+" "+q);}
    @Benchmark @OperationsPerInvocation(OPS) public long replay(){
        long h=0;for(Op op:trace){if(op.kind==0)h=h*31+model.digest(op.query);else model.apply(op);}return h;
    }
    public static void main(String[] args){
        for(String s:new String[]{"N","T0","G0","T1","T1A","G1","G1A","S4","S2","S1","S4A","S2A","S1A"})for(String scenario:args){
            MixedIndexCost b=new MixedIndexCost();b.structure=s;b.scenario=scenario;b.workload="balanced";b.setup();
            System.out.printf("%s,%s,%d%n",s,scenario,GraphLayout.parseInstance(b.model).totalSize());
        }
    }
}