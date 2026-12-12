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
public class HybridIndexCost {
    @Param({"N","T0","G0","T1A","G1A","S4A","S2A","S1A","S4H","S2H","S1H","S4J","S2J","S1J"}) public String structure;
    @Param({"d16","d64","d256","d1024","d4096","rareWide","absentTag","absentType","uniform1024","cluster1024"}) public String scenario;
    @Param({"tiny","mixed"}) public String geometry;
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
            this.kind=kind;array=kind.endsWith("A")||kind.endsWith("H")||kind.endsWith("J");cell=kind.startsWith("S")?Integer.parseInt(kind.substring(1,2)):0;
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
        int lower(double v,double r){return Math.max(0,(int)Math.floor((v-r)/cell));}
        int upper(double v,double r){return Math.min(15/cell,(int)Math.floor((v+r)/cell));}
        int cells(int a,int b,int c,int d,int e,int f){return Math.max(0,b-a+1)*Math.max(0,d-c+1)*Math.max(0,f-e+1);}
        boolean useCells(Section s,int count){
            if(kind.endsWith("H"))return s.base.list.size()>=64&&count<=32&&count*8<=s.base.list.size();
            if(kind.endsWith("J"))return s.base.list.size()>=64&&count<=128&&count*4<=s.base.list.size();
            return true;
        }
        int query(Q q){
            int n=0,lo=Math.max(0,(int)Math.floor((q.x-q.r)/16)),hi=Math.min(SECTIONS-1,(int)Math.floor((q.x+q.r)/16));
            for(int i=lo;i<=hi;i++){
                Section s=sections[i];
                if(kind.equals("T0")&&!s.counts.containsKey(q.type)||kind.equals("G0")&&!s.counts.containsKey(q.tag))continue;
                if(cell>0){
                    int a=lower(q.x-i*16,q.r),b=upper(q.x-i*16,q.r),c=lower(q.y,q.r),d=upper(q.y,q.r),e=lower(q.z,q.r),f=upper(q.z,q.r);
                    if(!useCells(s,cells(a,b,c,d,e,f))){
                        n=scan(s.base.entries(),q,n);
                        if(q.limit==1&&n>0)return n;
                        continue;
                    }
                    int start=n;
                    for(int x=a;x<=b;x++)for(int y=c;y<=d;y++)for(int z=e;z<=f;z++){
                        Posting p=s.posts.get(key(x,y,z));if(p!=null)n=scan(p.entries(),q,n);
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
        // Diagnostic replay only; same routing decision, actual visited section prefix.
        void routeAudit(Q q,int n,Audit audit){
            if(cell==0)return;
            int lo=Math.max(0,(int)Math.floor((q.x-q.r)/16)),hi=Math.min(SECTIONS-1,(int)Math.floor((q.x+q.r)/16));
            if(q.limit==1&&n>0)hi=entities[result[0]].section();
            for(int i=lo;i<=hi;i++){
                int count=cells(lower(q.x-i*16,q.r),upper(q.x-i*16,q.r),lower(q.y,q.r),upper(q.y,q.r),lower(q.z,q.r),upper(q.z,q.r));
                if(useCells(sections[i],count)){audit.indexSections++;audit.cells+=count;}else audit.fallbackSections++;
            }
        }
        long digest(Q q){int n=query(q);long h=n;for(int i=0;i<n;i++)h=h*31+result[i];return h;}
    }

    static final String[] STRUCTURES={"N","T0","G0","T1A","G1A","S4A","S2A","S1A","S4H","S2H","S1H","S4J","S2J","S1J"};
    static final class Audit {
        long queries,tagChanges,moves,within,crossSection,cross4,cross2,cross1,adds,removes,indexSections,fallbackSections,cells,first,unlimited;
        long hits,orderedDigest;
        String csv(){return queries+","+tagChanges+","+moves+","+within+","+crossSection+","+cross4+","+cross2+","+cross1+","+adds+","+removes+","+first+","+unlimited+","+hits+","+orderedDigest+","+indexSections+","+fallbackSections+","+cells;}
    }
    Model model; Op[] trace; E[] initial; Audit audit;
    static int density(String s){return s.startsWith("d")?Integer.parseInt(s.substring(1)):s.startsWith("absent")?256:1024;}
    static int prevalence(String s){return s.equals("absentTag")?0:s.equals("rareWide")?1:s.equals("uniform1024")?50:100;}
    Q probe(Random rng,int ordinal){
        E e=initial[rng.nextInt(initial.length)];
        double r=scenario.equals("rareWide")?8:geometry.equals("tiny")?0.1:new double[]{0.1,0.1,0.1,1,3,8,16}[ordinal%7];
        double x=e.x+(ordinal%5==0?0.25:0);
        return new Q(scenario.equals("absentType")?127:0,0,x,e.y,e.z,r,ordinal%4==0?0:1);
    }
    @Setup(Level.Trial) public void setup(){
        Random rng=new Random(782);int d=density(scenario),p=prevalence(scenario);initial=new E[d*SECTIONS];
        // Exact primary-tag cardinality per section; random identities, not probabilistic prevalence.
        for(int s=0;s<SECTIONS;s++){
            ArrayList<Integer> order=new ArrayList<>();for(int i=0;i<d;i++)order.add(i);Collections.shuffle(order,rng);
            boolean[] tagged=new boolean[d];for(int i=0;i<(int)Math.round(d*p/100.0);i++)tagged[order.get(i)]=true;
            for(int i=0;i<d;i++){
                int id=s*d+i;double x=rng.nextDouble()*16,y=rng.nextDouble()*16,z=rng.nextDouble()*16;
                if(scenario.startsWith("d")){x=Math.floor(x)+0.5;y=Math.floor(y)+0.5;z=Math.floor(z)+0.5;}
                if(scenario.equals("cluster1024")){x=4+x/4;y=4+y/4;z=4+z/4;}
                initial[id]=new E(id,i%10==0?1+i%126:0,(tagged[i]?1:0)|(rng.nextInt(8)<<1),s*16+x,y,z);
            }
        }
        int qCount=switch(workload){case "queryHeavy"->230;case "balanced"->128;case "mutationHeavy"->26;case "noQuery"->0;default->throw new AssertionError();};
        int pairs=(OPS-qCount)/2,ordinal=0;
        ArrayList<Op> ops=new ArrayList<>();
        ArrayList<Integer> kinds=new ArrayList<>();for(int i=0;i<pairs;i++)kinds.add(1+i%3);Collections.shuffle(kinds,rng);
        int moveOrdinal=0;
        for(int i=0;i<pairs;i++){
            E e=initial[rng.nextInt(initial.length)];int kind=kinds.get(i);
            int tag=(p==0||p==100)?1+rng.nextInt(3):rng.nextInt(TAGS);
            double x=e.x;
            if(kind==2){
                x=switch(moveOrdinal++%3){case 0->e.section()*16+Math.min(15.999,e.x%16+0.125);case 1->e.section()*16+15.999-e.x%16;default->(e.x+16)%64;};
                if(x==e.x)x=e.x-0.0625;
            }
            Op forward=new Op(kind,e.id,tag,x,probe(rng,ordinal));
            Op back=new Op(kind,e.id,tag,e.x,forward.query);
            // Distribute queries across reversible mutation pairs; at most one entity differs from initial state.
            int quota=(i+1)*qCount/pairs-i*qCount/pairs;
            int before=quota/3,inside=(quota-before)/2;
            for(int j=0;j<before;j++)ops.add(new Op(0,0,0,0,probe(rng,ordinal++)));
            ops.add(forward);
            for(int j=0;j<inside;j++)ops.add(new Op(0,0,0,0,probe(rng,ordinal++)));
            ops.add(back);
            for(int j=before+inside;j<quota;j++)ops.add(new Op(0,0,0,0,probe(rng,ordinal++)));
        }
        if(ops.size()!=OPS||ordinal!=qCount)throw new AssertionError("trace cardinality");
        trace=ops.toArray(Op[]::new);
        audit=verifyTrace();
        model=new Model(structure,initial);
    }
    // Independent reference: direct entity array, no maintained sections, postings, routing or query implementation.
    static void refApply(E[] ref,Op op){
        E e=ref[op.id];switch(op.kind){
            case 1 -> {if(e.live)e.tags^=1<<op.tag;}
            case 2 -> {if(e.live)e.x=op.x;}
            case 3 -> e.live=!e.live;
            default -> throw new AssertionError("bad reference op");
        }
    }
    static int refQuery(E[] ref,Q q,int[] out){
        int n=0;
        for(int s=0;s<SECTIONS;s++)for(E e:ref)if(e.live&&e.section()==s&&e.type==q.type&&(e.tags&(1<<q.tag))!=0
                &&Math.abs(e.x-q.x)<=q.r&&Math.abs(e.y-q.y)<=q.r&&Math.abs(e.z-q.z)<=q.r){
            out[n++]=e.id;if(q.limit==1)return n;
        }
        return n;
    }
    static int verify(Model m,E[] ref,Q q,int[] out){
        int a=m.query(q),b=refQuery(ref,q,out);
        if(a!=b||!Arrays.equals(m.result,0,a,out,0,b))throw new AssertionError("ordered result mismatch "+m.kind+" "+q);
        return a;
    }
    static int cellX(double x,int size){return (int)x/size;}
    Audit verifyTrace(){
        Model m=new Model(structure,initial);E[] ref=Arrays.stream(initial).map(E::copy).toArray(E[]::new);
        int[] out=new int[ref.length];Audit a=new Audit();
        for(Op op:trace){
            if(op.kind==0){
                int n=verify(m,ref,op.query,out);a.queries++;if(op.query.limit==1)a.first++;else a.unlimited++;
                if(n>0)a.hits++;a.orderedDigest=a.orderedDigest*31+n;for(int i=0;i<n;i++)a.orderedDigest=a.orderedDigest*31+out[i];
                m.routeAudit(op.query,n,a);
            }else{
                E e=ref[op.id];double oldX=e.x;boolean live=e.live;int oldTags=e.tags;
                refApply(ref,op);m.apply(op);
                E actual=m.entities[op.id];
                if(actual==e||actual.live!=e.live||actual.tags!=e.tags||actual.x!=e.x)throw new AssertionError("state mismatch");
                if(op.kind==1&&oldTags!=e.tags)a.tagChanges++;
                if(op.kind==2&&oldX!=e.x){
                    a.moves++;if((int)oldX/16!=e.section())a.crossSection++;else a.within++;
                    if(cellX(oldX,4)!=cellX(e.x,4))a.cross4++;
                    if(cellX(oldX,2)!=cellX(e.x,2))a.cross2++;
                    if(cellX(oldX,1)!=cellX(e.x,1))a.cross1++;
                }
                if(op.kind==3){if(live&&!e.live)a.removes++;else if(!live&&e.live)a.adds++;}
                // Both ends of movement/removal and every tag bit, including absent queries; full exact result order.
                for(int t=0;t<TAGS;t++){
                    verify(m,ref,new Q(e.type,t,oldX,e.y,e.z,0.1,0),out);
                    if(e.x!=oldX)verify(m,ref,new Q(e.type,t,e.x,e.y,e.z,0.1,0),out);
                }
            }
        }
        if(a.queries+a.tagChanges+a.moves+a.adds+a.removes!=OPS||a.adds!=a.removes)throw new AssertionError("unrealized operation");
        for(int i=0;i<initial.length;i++){
            E e=initial[i],r=ref[i],v=m.entities[i];
            if(!r.live||!v.live||e.x!=r.x||e.x!=v.x||e.tags!=r.tags||e.tags!=v.tags)throw new AssertionError("noncyclic trace");
        }
        for(int s=0;s<SECTIONS;s++){
            Section sec=m.sections[s];if(sec.base.list.size()!=density(scenario))throw new AssertionError("population drift");
            for(E e:sec.base.list)if(e.section()!=s||!e.live)throw new AssertionError("membership drift");
            if(sec.counts!=null){
                Map<Integer,Integer> expected=new HashMap<>();
                for(E e:sec.base.list)if(structure.equals("T0"))expected.merge(e.type,1,Integer::sum);else for(int t=0;t<TAGS;t++)if((e.tags&(1<<t))!=0)expected.merge(t,1,Integer::sum);
                if(!expected.equals(sec.counts))throw new AssertionError("counter drift");
            }
            if(sec.posts!=null){
                Map<Integer,List<Integer>> expected=new HashMap<>();
                for(E e:sec.base.list){
                    if(m.cell>0)expected.computeIfAbsent(m.cellKey(e),k->new ArrayList<>()).add(e.id);
                    else if(structure.startsWith("T1"))expected.computeIfAbsent(e.type,k->new ArrayList<>()).add(e.id);
                    else for(int t=0;t<TAGS;t++)if((e.tags&(1<<t))!=0)expected.computeIfAbsent(t,k->new ArrayList<>()).add(e.id);
                }
                if(!expected.keySet().equals(sec.posts.keySet()))throw new AssertionError("posting key drift");
                for(var entry:sec.posts.entrySet()){List<Integer> ids=new ArrayList<>();for(E e:entry.getValue().entries())ids.add(e.id);if(!ids.equals(expected.get(entry.getKey())))throw new AssertionError("posting drift");}
            }
        }
        return a;
    }
    @Benchmark @OperationsPerInvocation(OPS) public long replay(){
        long h=0;for(Op op:trace){if(op.kind==0)h=h*31+model.digest(op.query);else model.apply(op);}return h;
    }
    public static void main(String[] args){
        if(args.length!=4)throw new IllegalArgumentException("scenario structures geometries workloads");
        System.out.println("scenario,structure,geometry,workload,queries,tagChanges,moves,within,crossSection,cross4,cross2,cross1,adds,removes,first,unlimited,hits,orderedDigest,indexSections,fallbackSections,cells");
        for(String s:args[1].split(","))for(String g:args[2].split(","))for(String w:args[3].split(",")){
            HybridIndexCost b=new HybridIndexCost();b.scenario=args[0];b.structure=s;b.geometry=g;b.workload=w;b.setup();
            System.out.println(b.scenario+","+s+","+g+","+w+","+b.audit.csv());
        }
    }
}