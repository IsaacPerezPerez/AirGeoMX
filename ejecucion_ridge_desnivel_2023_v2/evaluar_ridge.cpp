// Evaluación LOSO anidada v2. Compilar con g++ -std=c++17 -O3.
// Entrada: solo O3 local, geometría y elevación CEM ya comprobadas.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
static constexpr int NS=32, NH=8760;
static const char* clsname[]={"menos_5","sin_geometria","borde","exterior","interior"};
struct Pt {double x,y;};
struct Station {string uid,code,zone;Pt p;double z;};
struct Feature {uint8_t state=0;array<int,5> donors{};array<double,5> distance{},weight{};double delta_z=0;uint32_t donor_mask=0;};
struct Stats {uint64_t n=0;long double sx=0,sxx=0,sy=0,sxy=0;void add(double x,double y){n++;sx+=x;sxx+=(long double)x*x;sy+=y;sxy+=(long double)x*y;}};
struct Fit {int stations=0;uint64_t rows=0;double mu=0,sd=0,intercept=0,slope=0,lambda=0;};
static vector<Station> S;
static array<vector<int>,NS> rankj;
static array<unordered_map<uint32_t,Feature>,NS> feature_cache;
static vector<double> values;
static array<uint32_t,NH> masks{};
static array<string,NH> dates{};
static array<int,NH> hours{};
static array<double,3> lambdas{};
static uint64_t nested_checks=0;

static double cross(Pt a,Pt b,Pt c){return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);}
static uint8_t geometry(int target,const array<int,5>& donors){
    vector<Pt> p;for(int j:donors)p.push_back(S[j].p);
    sort(p.begin(),p.end(),[](Pt a,Pt b){return a.x!=b.x?a.x<b.x:a.y<b.y;});
    p.erase(unique(p.begin(),p.end(),[](Pt a,Pt b){return a.x==b.x&&a.y==b.y;}),p.end());
    if(p.size()<3)return 1;
    vector<Pt> low,high;
    for(auto q:p){while(low.size()>=2&&cross(low[low.size()-2],low.back(),q)<=0)low.pop_back();low.push_back(q);}
    for(auto it=p.rbegin();it!=p.rend();++it){auto q=*it;while(high.size()>=2&&cross(high[high.size()-2],high.back(),q)<=0)high.pop_back();high.push_back(q);}
    low.pop_back();high.pop_back();low.insert(low.end(),high.begin(),high.end());
    double area2=0,margin=numeric_limits<double>::infinity();
    for(size_t k=0;k<low.size();k++){auto a=low[k],b=low[(k+1)%low.size()];area2+=a.x*b.y-b.x*a.y;margin=min(margin,cross(a,b,S[target].p)/hypot(a.x-b.x,a.y-b.y));}
    if(abs(area2)/2<=0.0001)return 1;
    return margin>0.01?4:margin>=-0.01?2:3;
}
static const Feature& feature(int target,uint32_t available){
    available&=~(uint32_t(1)<<target);
    Feature f;int n=0;
    for(int j:rankj[target])if(available&(uint32_t(1)<<j)){f.donors[n]=j;f.distance[n]=hypot(S[target].p.x-S[j].p.x,S[target].p.y-S[j].p.y);f.donor_mask|=uint32_t(1)<<j;if(++n==5)break;}
    auto& cache=feature_cache[target];auto it=cache.find(f.donor_mask);if(it!=cache.end())return it->second;
    if(n<5){f.state=0;return cache.emplace(f.donor_mask,f).first->second;}
    f.state=geometry(target,f.donors);
    double mind=*min_element(f.distance.begin(),f.distance.end());
    int zeros=0;for(double d:f.distance)if(d<=1e-6)zeros++;
    if(zeros){for(int k=0;k<5;k++)f.weight[k]=f.distance[k]<=1e-6?1.0/zeros:0.0;}
    else{long double sum=0;for(int k=0;k<5;k++){f.weight[k]=pow(mind/f.distance[k],2);sum+=f.weight[k];}for(double& w:f.weight)w/=double(sum);}
    long double weighted_z=0,sumw=0;for(int k=0;k<5;k++){weighted_z+=(long double)f.weight[k]*S[f.donors[k]].z;sumw+=f.weight[k];}
    if(abs(double(sumw)-1)>1e-12)throw runtime_error("Pesos IDW no suman uno");
    f.delta_z=S[target].z-double(weighted_z);
    return cache.emplace(f.donor_mask,f).first->second;
}
static double val(int h,int j){return values[size_t(h)*NS+j];}
static double idw(int h,const Feature& f){long double sum=0;for(int k=0;k<5;k++){double v=val(h,f.donors[k]);if(!isfinite(v))throw runtime_error("Donante no numerico elegido");sum+=(long double)f.weight[k]*v;}return double(sum);}
static void check_excluded(const Feature& f,uint32_t excluded){if(f.donor_mask&excluded)throw runtime_error("Fuga de donante retenido o pseudoobjetivo");nested_checks++;}

static Fit fit(const array<Stats,NS>& by_station,double lambda){
    Fit out;out.lambda=lambda;long double mx=0,my=0,exx=0,exy=0;
    for(const auto& st:by_station)if(st.n){out.stations++;out.rows+=st.n;mx+=st.sx/st.n;my+=st.sy/st.n;exx+=st.sxx/st.n;exy+=st.sxy/st.n;}
    if(out.stations<2)throw runtime_error("Menos de dos estaciones para ajuste");
    mx/=out.stations;my/=out.stations;exx/=out.stations;exy/=out.stations;
    long double var=max((long double)0,exx-mx*mx);
    out.mu=double(mx);out.sd=var>1e-20?sqrt(double(var)):0.0;out.intercept=double(my);
    if(out.sd>0){long double cov=exy-mx*my;out.slope=double((cov/out.sd)/(1.0L+lambda));}
    return out;
}
static double corrected(double base,double x,const Fit& f,bool* truncated=nullptr){
    double raw=base+f.intercept+(f.sd>0?f.slope*((x-f.mu)/f.sd):0);
    if(truncated)*truncated=raw<0;
    return max(0.0,raw);
}
static void load(const string& dir){
    ifstream st(dir+"/estaciones_32.tsv");if(!st)throw runtime_error("Falta estaciones_32.tsv");string line;getline(st,line);
    while(getline(st,line)){stringstream ss(line);vector<string> c;string v;while(getline(ss,v,'\t'))c.push_back(v);if(c.size()!=7||stoi(c[0])!=int(S.size()))throw runtime_error("TSV de estaciones incorrecto");S.push_back({c[1],c[2],c[3],{stod(c[4]),stod(c[5])},stod(c[6])});}
    if(S.size()!=NS)throw runtime_error("No hay 32 estaciones");
    for(int i=0;i<NS;i++){vector<pair<double,int>> pairs;for(int j=0;j<NS;j++)if(i!=j)pairs.push_back({hypot(S[i].p.x-S[j].p.x,S[i].p.y-S[j].p.y),j});sort(pairs.begin(),pairs.end(),[](auto a,auto b){return a.first!=b.first?a.first<b.first:S[a.second].code<S[b.second].code;});for(size_t k=1;k<pairs.size();k++)if(pairs[k].first-pairs[k-1].first<=1e-6)throw runtime_error("Empate de distancia no cubierto por orden fijo");for(auto q:pairs)rankj[i].push_back(q.second);}
    ifstream f(dir+"/valores_O3_32x8760.bin",ios::binary);if(!f)throw runtime_error("Falta matriz O3");values.resize(size_t(NH)*NS);f.read(reinterpret_cast<char*>(values.data()),values.size()*sizeof(double));if(!f)throw runtime_error("Matriz O3 corta");char extra;if(f.read(&extra,1))throw runtime_error("Matriz O3 larga");
    uint64_t numeric=0;for(int h=0;h<NH;h++)for(int j=0;j<NS;j++)if(isfinite(val(h,j))){masks[h]|=uint32_t(1)<<j;numeric++;}if(numeric!=212041)throw runtime_error("Disponibilidad O3 inesperada");
    ifstream pf(dir+"/parametros.txt");if(!(pf>>lambdas[0]>>lambdas[1]>>lambdas[2])||lambdas!=array<double,3>{0.01,0.1,1.0})throw runtime_error("Penalizaciones distintas de v2");
    int mdays[]={31,28,31,30,31,30,31,31,30,31,30,31};int h=0;for(int m=1;m<=12;m++)for(int d=1;d<=mdays[m-1];d++)for(int hr=0;hr<24;hr++){ostringstream date;date<<"2023-"<<setfill('0')<<setw(2)<<m<<"-"<<setw(2)<<d;dates[h]=date.str();hours[h]=hr;h++;}if(h!=NH)throw runtime_error("Calendario incorrecto");
}

static void basic_tests(const string& dir){
    // Dos estaciones con igual peso total y cuatro puntos y=x+1.
    array<Stats,NS> st{};st[0].add(0,1);st[0].add(2,3);st[1].add(4,5);st[1].add(6,7);
    Fit toy=fit(st,1.0);if(abs(toy.mu-3)>1e-12||abs(toy.sd-sqrt(5.0))>1e-12||abs(toy.intercept-4)>1e-12||abs(toy.slope-sqrt(5.0)/2)>1e-12)throw runtime_error("Prueba de escalado/Ridge fallida");
    bool trunc=false;double zero=corrected(-10,0,toy,&trunc);if(zero!=0||!trunc)throw runtime_error("Prueba de truncamiento fallida");
    double best=1e9,chosen=0;for(double lambda:lambdas){double score=1.0;if(score<best||(score==best&&lambda>chosen)){best=score;chosen=lambda;}}if(chosen!=1.0)throw runtime_error("Prueba de empate lambda fallida");
    bool changed=false,missing=false,nested=false;int witness_target=-1,witness_h=-1,nested_target=-1,nested_h=-1,nested_outer=-1,nested_inner=-1,missing_target=-1,missing_h=-1;Feature before,after,nested_feature;
    for(int h=0;h<NH&&(!changed||!missing||!nested);h++)for(int target=0;target<NS;target++){
        if(!isfinite(val(h,target))&&!missing){missing=true;missing_target=target;missing_h=h;}
        const auto& f=feature(target,masks[h]);if(f.state==0)continue;
        check_excluded(f,uint32_t(1)<<target);
        int removed=f.donors[0];const auto& g=feature(target,masks[h]&~(uint32_t(1)<<removed));
        if(g.state!=0 && g.donor_mask!=f.donor_mask && !changed){changed=true;witness_target=target;witness_h=h;before=f;after=g;}
        int outer=removed;int inner=target==0?1:0;if(inner==outer)inner=2;
        int pseudo=target;if(pseudo!=outer&&pseudo!=inner){auto const& n=feature(pseudo,masks[h]&~((uint32_t(1)<<outer)|(uint32_t(1)<<inner)|(uint32_t(1)<<pseudo)));check_excluded(n,(uint32_t(1)<<outer)|(uint32_t(1)<<inner)|(uint32_t(1)<<pseudo));if(n.state!=0&&!nested){nested=true;nested_target=pseudo;nested_h=h;nested_outer=outer;nested_inner=inner;nested_feature=n;}}
    }
    if(!changed||!missing||!nested)throw runtime_error("Faltan testigos de cambio de donante/faltante/exclusion anidada");
    ofstream out(dir+"/pruebas_kernel.txt");out<<setprecision(17)<<"Ridge ponderado: mu="<<toy.mu<<" sd="<<toy.sd<<" intercepto="<<toy.intercept<<" beta="<<toy.slope<<"\n";
    out<<"Truncamiento negativo: "<<trunc<<"\nEmpate lambda: "<<chosen<<"\nFaltante: "<<missing<<"\nExclusion anidada: "<<nested<<"\n";
    out<<"Cambio de donantes: objetivo="<<S[witness_target].code<<" fecha="<<dates[witness_h]<<" hora="<<hours[witness_h]<<" retirado="<<S[before.donors[0]].code<<" antes=";
    for(int k=0;k<5;k++)out<<S[before.donors[k]].code<<(k<4?";":"");
    out<<" despues=";
    for(int k=0;k<5;k++)out<<S[after.donors[k]].code<<(k<4?";":"");
    out<<"\n";
    out<<"Faltante: "<<S[missing_target].code<<" "<<dates[missing_h]<<" "<<hours[missing_h]<<"\n";
    ofstream probe(dir+"/pruebas_donantes.csv");probe<<setprecision(17);
    probe<<"tipo,objetivo,hora_indice,excluidos_indice,donantes_indice,pesos_IDW,delta_z_m,clase\n";
    auto emit_probe=[&](const string& kind,int t,int h,const string& ban,const Feature& f){
        probe<<kind<<","<<S[t].code<<","<<h<<","<<ban<<",";
        for(int k=0;k<5;k++)probe<<f.donors[k]<<(k<4?";":",");
        for(int k=0;k<5;k++)probe<<f.weight[k]<<(k<4?";":",");
        probe<<f.delta_z<<","<<clsname[f.state]<<"\n";
    };
    emit_probe("antes",witness_target,witness_h,to_string(witness_target),before);
    emit_probe("despues",witness_target,witness_h,to_string(witness_target)+";"+to_string(before.donors[0]),after);
    emit_probe("anidado",nested_target,nested_h,to_string(nested_outer)+";"+to_string(nested_inner)+";"+to_string(nested_target),nested_feature);
    cout<<"Pruebas pequeñas: OK; testigo de cambio "<<S[witness_target].code<<" "<<dates[witness_h]<<" "<<hours[witness_h]<<"\n";
}

static void check_baseline(){
    uint64_t interior=0,evaluable=0,exterior_ref=0;
    for(int h=0;h<NH;h++)for(int target=0;target<NS;target++){
        const Feature& f=feature(target,masks[h]);
        if(f.state==4){interior++;if(isfinite(val(h,target)))evaluable++;}
        if(f.state==3&&isfinite(val(h,target)))exterior_ref++;
    }
    if(interior!=118869||evaluable!=89711||exterior_ref!=122013)throw runtime_error("Geometria base no reproduce viabilidad v2");
    cout<<"Cobertura base comprobada: "<<interior<<" interiores, "<<evaluable<<" evaluables, "<<exterior_ref<<" exteriores con referencia\n";
}

static array<Stats,NS> training_stats(int outer,int inner){
    array<Stats,NS> stats{};uint32_t excluded=(uint32_t(1)<<outer)|(inner>=0?(uint32_t(1)<<inner):0);
    for(int pseudo=0;pseudo<NS;pseudo++)if(pseudo!=outer&&pseudo!=inner){
        uint32_t ban=excluded|(uint32_t(1)<<pseudo);
        for(int h=0;h<NH;h++)if(masks[h]&(uint32_t(1)<<pseudo)){
            const Feature& f=feature(pseudo,masks[h]&~ban);if(f.state!=4)continue;
            check_excluded(f,ban);
            double base=idw(h,f);stats[pseudo].add(f.delta_z,val(h,pseudo)-base);
        }
    }
    return stats;
}

static void write_header(ofstream& out){out<<"objetivo_uid,objetivo,zona,fecha,hora,clase_geometrica,donantes_UID,donantes_codigo,distancias_m,pesos_IDW,O3_donantes_ppm,z_donantes_m,z_objetivo_m,delta_z_m,delta_z_escalado,lambda,media_delta_z_entrenamiento_m,desviacion_delta_z_entrenamiento_m,beta0_ppm,beta_z_ppm,observacion_ppm,NN_ppm,IDW_ppm,Ridge_bruto_ppm,Ridge_ppm,truncado\n";}
static void write_prediction(ofstream& out,int target,int h,const Feature& f,const Fit& fitval){
    double base=idw(h,f),x=f.delta_z,scaled=fitval.sd>0?(x-fitval.mu)/fitval.sd:0;
    double raw=base+fitval.intercept+fitval.slope*scaled;double ridge=max(0.0,raw);
    out<<S[target].uid<<","<<S[target].code<<","<<S[target].zone<<","<<dates[h]<<","<<hours[h]<<","<<clsname[f.state]<<",";
    for(int k=0;k<5;k++)out<<S[f.donors[k]].uid<<(k<4?";":",");
    for(int k=0;k<5;k++)out<<S[f.donors[k]].code<<(k<4?";":",");
    for(int k=0;k<5;k++)out<<f.distance[k]<<(k<4?";":",");
    for(int k=0;k<5;k++)out<<f.weight[k]<<(k<4?";":",");
    for(int k=0;k<5;k++)out<<val(h,f.donors[k])<<(k<4?";":",");
    for(int k=0;k<5;k++)out<<S[f.donors[k]].z<<(k<4?";":",");
    out<<S[target].z<<","<<x<<","<<scaled<<","<<fitval.lambda<<","<<fitval.mu<<","<<fitval.sd<<","<<fitval.intercept<<","<<fitval.slope<<","<<val(h,target)<<","<<val(h,f.donors[0])<<","<<base<<","<<raw<<","<<ridge<<","<<(raw<0?1:0)<<"\n";
}

static void evaluate(const string& dir){
    ofstream inner(dir+"/seleccion_interna_992.csv");inner<<setprecision(17);
    inner<<"externo_uid,externo,interno_uid,interno,entrenamiento_estaciones,entrenamiento_filas,validacion_interior_n,media_delta_z_m,desviacion_delta_z_m,MAE_lambda_0_01,MAE_lambda_0_1,MAE_lambda_1\n";
    ofstream folds(dir+"/ajustes_externos_32.csv");folds<<setprecision(17);
    folds<<"externo_uid,externo,zona,lambda_elegida,internos_evaluables,MAE_interno_lambda_0_01,MAE_interno_lambda_0_1,MAE_interno_lambda_1,entrenamiento_estaciones,entrenamiento_filas,media_delta_z_m,desviacion_delta_z_m,beta0_ppm,beta_z_ppm,interior_con_referencia,exterior_con_referencia,truncados_interior,truncados_exterior\n";
    ofstream inside(dir+"/predicciones_interiores.csv");inside<<setprecision(17);write_header(inside);
    ofstream outside(dir+"/predicciones_exteriores_experimentales.csv");outside<<setprecision(17);write_header(outside);
    for(int outer=0;outer<NS;outer++){
        array<long double,3> station_mae_sum{};int valid_folds=0;
        for(int held=0;held<NS;held++)if(held!=outer){
            auto stats=training_stats(outer,held);
            array<Fit,3> fitted;for(int a=0;a<3;a++)fitted[a]=fit(stats,lambdas[a]);
            array<long double,3> ae{};uint64_t n=0;uint32_t ban=(uint32_t(1)<<outer)|(uint32_t(1)<<held);
            for(int h=0;h<NH;h++)if(masks[h]&(uint32_t(1)<<held)){
                const Feature& f=feature(held,masks[h]&~ban);if(f.state!=4)continue;
                check_excluded(f,ban);double base=idw(h,f),ref=val(h,held);n++;
                for(int a=0;a<3;a++)ae[a]+=abs(corrected(base,f.delta_z,fitted[a])-ref);
            }
            inner<<S[outer].uid<<","<<S[outer].code<<","<<S[held].uid<<","<<S[held].code<<","<<fitted[0].stations<<","<<fitted[0].rows<<","<<n<<","<<fitted[0].mu<<","<<fitted[0].sd<<",";
            if(n){valid_folds++;for(int a=0;a<3;a++){double mae=double(ae[a]/n);station_mae_sum[a]+=mae;inner<<mae<<(a<2?",":"");}}
            else inner<<",,";
            inner<<"\n";
        }
        if(valid_folds<2)throw runtime_error("Menos de dos estaciones internas evaluables");
        array<double,3> score;for(int a=0;a<3;a++)score[a]=double(station_mae_sum[a]/valid_folds);
        int chosen=0;for(int a=1;a<3;a++)if(score[a]<score[chosen]||(score[a]==score[chosen]&&lambdas[a]>lambdas[chosen]))chosen=a;
        Fit final_fit=fit(training_stats(outer,-1),lambdas[chosen]);
        uint64_t ni=0,ne=0,ti=0,te=0;uint32_t ban=uint32_t(1)<<outer;
        for(int h=0;h<NH;h++)if(masks[h]&(uint32_t(1)<<outer)){
            const Feature& f=feature(outer,masks[h]&~ban);if(f.state!=4&&f.state!=3)continue;
            check_excluded(f,ban);bool truncated=false;corrected(idw(h,f),f.delta_z,final_fit,&truncated);
            if(f.state==4){write_prediction(inside,outer,h,f,final_fit);ni++;ti+=truncated;}
            else{write_prediction(outside,outer,h,f,final_fit);ne++;te+=truncated;}
        }
        folds<<S[outer].uid<<","<<S[outer].code<<","<<S[outer].zone<<","<<final_fit.lambda<<","<<valid_folds<<","<<score[0]<<","<<score[1]<<","<<score[2]<<","<<final_fit.stations<<","<<final_fit.rows<<","<<final_fit.mu<<","<<final_fit.sd<<","<<final_fit.intercept<<","<<final_fit.slope<<","<<ni<<","<<ne<<","<<ti<<","<<te<<"\n";
        cout<<S[outer].code<<" lambda="<<final_fit.lambda<<" internos="<<valid_folds<<" interior="<<ni<<" exterior="<<ne<<flush<<"\n";
    }
    cout<<"Exclusiones de donantes verificadas: "<<nested_checks<<"\n";
}

int main(int argc,char** argv){
    try{
        if(argc!=3)throw runtime_error("Uso: evaluar_ridge.exe carpeta --check|--evaluate");
        string dir=argv[1],mode=argv[2];load(dir);basic_tests(dir);check_baseline();
        if(mode=="--evaluate")evaluate(dir);else if(mode!="--check")throw runtime_error("Modo desconocido");
        return 0;
    }catch(const exception& e){cerr<<"ERROR: "<<e.what()<<"\n";return 1;}
}
