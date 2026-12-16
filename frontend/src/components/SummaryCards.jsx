import { Activity, ShieldCheck, ShieldAlert, OctagonAlert, Database, Plus, Cpu, Server, BrainCircuit } from "lucide-react";
import { risks, pct } from "./shared";

function Distribution({items, total}){
  if (!total || total !== items.length)
    return <div className="panel"><h2>Risk dağılımı ve eğilim</h2><p className="mt-4">{total?
      "İlk 100 kayıt tüm geçmişi kapsamıyor. Dağılım ve eğilim hesaplanmadı.":
      "Henüz kayıt yok. İlk analizi yaptıktan sonra risk dağılımını burada görebilirsiniz."}</p></div>;
  const dates = {};
  for(const row of items){
    const d = new Date(row.created_at);
    d.setHours(0,0,0,0);
    dates[+d]=(dates[+d]||0)+1;
  }
  const days=Object.keys(dates).sort((a,b)=>a-b);
  const max=Math.max(...Object.values(dates));
  let stop=0;
  const bands=Object.keys(risks).map(key=>{
    const count=items.filter(x=>x.risk_level===key).length;
    const start=stop;
    stop+=count*100/total;
    return {key,count,gradient:"var(--"+key+") "+start+"% "+stop+"%"};
  });
  return <div className="panel">
    <h2>Risk dağılımı</h2>
    <div className="spread my-4">
      <div className="ring" style={{background:"conic-gradient("+bands.map(x=>x.gradient).join(",")+")"}}><strong>{total}</strong></div>
      <div className="flex-1">{bands.map(({key,count})=><div key={key} className="spread py-1">
        <span><i style={{background:"var(--"+key+")"}}/>{risks[key]}</span><b>{count}</b>
      </div>)}</div>
    </div>
    <div className="divider">Analiz yapılan günler</div>
    {days.length<2?<p>Tüm analizler aynı gün yapıldı. Eğilim için en az iki gün gerekli.</p>:
      <div className="trend">{days.map(day=>{
        const label=new Date(+day).toLocaleDateString("tr-TR");
        return <div key={day} title={label+" · "+dates[day]+" analiz"}>
          {dates[day]}<div style={{height:dates[day]*45/max}}/>{label}
        </div>;
      })}</div>}
  </div>;
}

export default function SummaryCards({logs, metrics, health, navigate}){
  const s=logs?.summary;
  const version=metrics?.active_version;
  const accuracy=metrics?.comparison?.[version]?.accuracy ?? (version===metrics?.model_version?metrics?.accuracy:null);
  return <>
    <div className="stats">{[
      ["Toplam Analiz",s?.total_events,Activity,"#53ccff"],
      ["Normal Trafik",s?.benign_count,ShieldCheck,"var(--low)"],
      ["Tespit Edilen Tehdit",s?.threat_count,ShieldAlert,"var(--high)"],
      ["Kritik Risk",s?.critical_count,OctagonAlert,"var(--critical)"]
    ].map(([title,value,Icon,color])=><div className="panel" key={title}>
      <div className="spread"><span>{title}</span><Icon style={{color}}/></div>
      <strong>{value?.toLocaleString("tr-TR")??"—"}</strong>
    </div>)}</div>
    <div className="overview">
      {logs?<Distribution items={logs.items} total={s.total_events}/>:<div className="panel">Dağılım bekleniyor…</div>}
      <div className="panel">
        <h2><Cpu/> Aktif model</h2>
        {metrics?<><h3 className="mt-4">Random Forest {version.toUpperCase()}</h3>
          <strong className="score">{accuracy==null?"—":pct(accuracy)}</strong>
          <p>V2 sentetik test kümesinde doğruluk</p>
          <div className="divider">Veri kümesi · {(metrics.test_size+metrics.train_size).toLocaleString("tr-TR")} kayıt</div>
          <p>{metrics.train_size.toLocaleString("tr-TR")} eğitim · {metrics.test_size.toLocaleString("tr-TR")} test</p>
        </>:<p>Model bilgisi bekleniyor.</p>}
      </div>
      <div className="panel">
        <h2>Servis durumu</h2>
        {[[Server,"API",health?.status==="ok"||health?.status==="degraded"],[Database,"PostgreSQL",health?.database==="ok"],[BrainCircuit,"ML modeli",health?.ml_model_ready]].map(([Icon,label,ok])=>
          <div className="spread service" key={label}><span className="flex items-center gap-2"><Icon/>{label}</span>
            <span className={ok?"low":"medium"}>● {ok?"Hazır":health?.status==="error"&&label==="API"?"Erişilemiyor":!health||health.status==="error"?"Bilinmiyor":"Hazır değil"}</span>
          </div>)}
        <div className="actions mt-4">
          <button className="primary" onClick={()=>navigate("Tehdit Analizi")}><Plus/>Manuel analiz</button>
          <button onClick={()=>navigate("PostgreSQL Analizi")}><Database/>PostgreSQL</button>
        </div>
      </div>
    </div>
  </>;
}
