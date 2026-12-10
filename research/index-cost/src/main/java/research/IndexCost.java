package research;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jol.info.GraphLayout;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations=3,time=200,timeUnit=TimeUnit.MILLISECONDS)
@Measurement(iterations=5,time=200,timeUnit=TimeUnit.MILLISECONDS)
@Fork(3)
@State(Scope.Thread)
public class IndexCost {
    @Param({"N","T0","T1","G0","G1","S8","S4","S2","S1"}) public String structure;
    @Param({"256","1024","4096"}) public int density;
    @Param({"1","100"}) public int prevalence;
    @Param({"tiny","absent","wide","rareType"}) public String shape;
    static final class E {
        final int id, type; boolean tag; double x,y,z;
        E(int id,int type,boolean tag,double x,double y,double z){this.id=id;this.type=type;this.tag=tag;this.x=x;this.y=y;this.z=z;}
    }
    static final class Index {
        final String kind; final int cell;
        final E[] all;
        final int[] types;
        int tags;
        final TreeMap<Integer,E>[] postings;
        final Map<Integer,TreeMap<Integer,E>> cells;
        @SuppressWarnings("unchecked") Index(String kind,E[] all){
            this.kind=kind;this.all=all;
            cell=kind.startsWith("S")?Integer.parseInt(kind.substring(1)):0;
            types=kind.equals("T0")?new int[3]:null;
            postings=kind.equals("T1")||kind.equals("G1")?new TreeMap[3]:null;
            if(postings!=null)for(int i=0;i<3;i++)postings[i]=new TreeMap<>();
            cells=cell>0?new HashMap<>():null;
            for(E e:all) add(e);
        }
        int key(int x,int y,int z){return (x*16+y)*16+z;}
        int key(E e){return key((int)e.x/cell,(int)e.y/cell,(int)e.z/cell);}
        void add(E e){
            if(types!=null)types[e.type]++;
            if(kind.equals("G0")&&e.tag)tags++;
            if(kind.equals("T1"))postings[e.type].put(e.id,e);
            if(kind.equals("G1")&&e.tag)postings[0].put(e.id,e);
            if(cells!=null)cells.computeIfAbsent(key(e),k->new TreeMap<>()).put(e.id,e);
        }
        void remove(E e){
            if(types!=null)types[e.type]--;
            if(kind.equals("G0")&&e.tag)tags--;
            if(kind.equals("T1"))postings[e.type].remove(e.id);
            if(kind.equals("G1")&&e.tag)postings[0].remove(e.id);
            if(cells!=null){int k=key(e);var p=cells.get(k);p.remove(e.id);if(p.isEmpty())cells.remove(k);}
        }
        void toggle(E e){
            if(kind.equals("G0"))tags+=e.tag?-1:1;
            if(kind.equals("G1")){if(e.tag)postings[0].remove(e.id);else postings[0].put(e.id,e);}
            e.tag=!e.tag;
        }
        void move(E e,double x){
            if(cells!=null && (int)e.x/cell!=(int)x/cell){remove(e);e.x=x;add(e);}else e.x=x;
        }
        boolean match(E e,int type,double x,double y,double z,double radius){
            return e.type==type && Math.abs(e.x-x)<=radius && Math.abs(e.y-y)<=radius && Math.abs(e.z-z)<=radius && e.tag;
        }
        // Ordered first match or full result digest. Point entities and one section only.
        long query(int type,double x,double y,double z,double r,boolean first){
            if(types!=null&&types[type]==0||kind.equals("G0")&&tags==0)return 0;
            if(cells!=null){
                int best=Integer.MAX_VALUE; long sum=0;
                for(int a=Math.max(0,(int)Math.floor((x-r)/cell));a<=Math.min(15/cell,(int)Math.floor((x+r)/cell));a++)
                for(int b=Math.max(0,(int)Math.floor((y-r)/cell));b<=Math.min(15/cell,(int)Math.floor((y+r)/cell));b++)
                for(int c=Math.max(0,(int)Math.floor((z-r)/cell));c<=Math.min(15/cell,(int)Math.floor((z+r)/cell));c++){
                    var p=cells.get(key(a,b,c));if(p==null)continue;
                    for(E e:p.values()){
                        if(first&&e.id>=best)break;
                        if(match(e,type,x,y,z,r)){if(first){best=e.id;break;}sum+=e.id+1L;}
                    }
                }
                return first?(best==Integer.MAX_VALUE?0:best+1L):sum;
            }
            Iterable<E> candidates=kind.equals("T1")?postings[type].values():kind.equals("G1")?postings[0].values():Arrays.asList(all);
            long sum=0;for(E e:candidates)if(match(e,type,x,y,z,r)){if(first)return e.id+1L;sum+=e.id+1L;}return sum;
        }
    }
    Index index; E[] entities; double[] xs,ys,zs; int cursor; int type; double radius; boolean first;
    @Setup public void setup(){
        Random rng=new Random(782);
        entities=new E[density];for(int i=0;i<density;i++)entities[i]=new E(i,i%10==0?1:0,rng.nextInt(100)<prevalence,rng.nextDouble()*16,rng.nextDouble()*16,rng.nextDouble()*16);
        index=new Index(structure,entities);
        xs=new double[128];ys=new double[128];zs=new double[128];
        for(int i=0;i<128;i++){E e=entities[rng.nextInt(density)];xs[i]=e.x;ys[i]=e.y;zs[i]=e.z;}
        radius=shape.equals("wide")?8:0.1;type=shape.equals("absent")?2:shape.equals("rareType")?1:0;first=!shape.equals("wide");
        Index baseline=new Index("N",entities);
        for(int i=0;i<128;i++)verify(baseline,i);
        for(int i=0;i<128;i++){
            E e=entities[i%density];index.toggle(e);index.move(e,15.999-e.x);index.remove(e);index.add(e);
            verify(baseline,i);
            index.move(e,15.999-e.x);index.toggle(e);verify(baseline,i);
        }
    }
    void verify(Index baseline,int i){for(boolean f:new boolean[]{true,false})if(index.query(type,xs[i],ys[i],zs[i],radius,f)!=baseline.query(type,xs[i],ys[i],zs[i],radius,f))throw new AssertionError("query mismatch "+structure);}
    @Benchmark public long lookup(){int i=cursor++&127;return index.query(type,xs[i],ys[i],zs[i],radius,first);}
    @Benchmark public int tagPair(){E e=entities[(cursor++&Integer.MAX_VALUE)%density];index.toggle(e);index.toggle(e);return e.tag?1:0;}
    @Benchmark public int movePair(){E e=entities[(cursor++&Integer.MAX_VALUE)%density];double x=e.x;index.move(e,15.999-x);index.move(e,x);return (int)e.x;}
    @Benchmark public int membershipPair(){E e=entities[(cursor++&Integer.MAX_VALUE)%density];index.remove(e);index.add(e);return e.id;}
    public static void main(String[] args){
        for(String s:new String[]{"N","T0","T1","G0","G1","S8","S4","S2","S1"})for(int d:new int[]{256,1024,4096})for(int p:new int[]{1,100}){
            IndexCost b=new IndexCost();b.structure=s;b.density=d;b.prevalence=p;b.shape="tiny";b.setup();
            System.out.printf("%s,%d,%d,%d%n",s,d,p,GraphLayout.parseInstance(b.index).totalSize());
        }
    }
}