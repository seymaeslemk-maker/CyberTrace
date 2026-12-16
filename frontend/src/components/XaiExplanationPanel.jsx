import {Activity, Fingerprint, Lightbulb} from "lucide-react";
import {FEATURE_FIELDS} from "../constants/features";
import {risks,pct,versionOf,sourceOf,displayValue} from "./shared";

const tips={
  failed_login_attempts:"Başarısız oturum açma kayıtlarını ve hesap sahibinin etkinliğini doğrulayın.",
  data_transfer_kbps:"Aktarımın planlı bir yedeklemeyle ilişkisini kontrol edin.",
  off_hours_activity:"Mesai dışı işlem için yetki kaydını doğrulayın.",
  unusual_port_access:"Kullanılan servisin yetkili uygulama listesinde olduğunu doğrulayın.",
  unique_dst_ports:"Hedef servisleri beklenen kullanım profiliyle karşılaştırın.",
  request_frequency_per_min:"İstek yoğunluğunu aynı saatlerdeki olağan trafikle karşılaştırın.",
  connection_duration_sec:"Oturum süresini kullanıcının olağan etkinliğiyle karşılaştırın.",
  packet_size_bytes:"Paket boyutunu uygulamanın olağan trafiğiyle karşılaştırın."
};

export default function XaiExplanationPanel({analysis:a,busy,showTitle=true}){
  if(!a) return <section className="panel empty" role="status">
    <h2><Activity/>Karar açıklaması</h2>
    <div><Fingerprint size={58}/><h3>{busy?"Model çalışıyor…":"Analiz bekleniyor"}</h3>
      <p>Tehdit skoru, risk seviyesi ve sekiz özelliğin karara etkisi burada gösterilecek.</p>
    </div>
  </section>;
  const parts=(a.feature_contributions||[]).map(item=>{
    const field=FEATURE_FIELDS.find(f=>f.key===item.feature);
    const raw=Number(item.shap_value??item.lime_weight??0);
    const sign=item.direction==="increases_threat"?1:item.direction==="decreases_threat"?-1:Math.sign(raw);
    return {...item,field,sign,name:field?.label||item.label,impact:Number(item.impact_percent||0),raw};
  }).sort((x,y)=>y.impact-x.impact);
  const dominant=parts.filter(x=>x.sign&&x.impact).slice(0,2);
  const positive=parts.find(x=>x.sign>0&&x.impact);
  const method=a.explanation_method.toUpperCase();
  return <section className="panel explanation">
    {showTitle&&<h2><Activity/>Analiz #{a.id}</h2>}
    <p className="mt-2">{sourceOf(a)} · Random Forest {versionOf(a)} · {method}{a.model_run_id?" · Eğitim #"+a.model_run_id:""}</p>
    {!a.source_log_id&&<p>{a.source_ip} → {a.destination_ip}</p>}
    <div className="spread scoreline">
      <div><small>Tehdit skoru</small><strong className={a.is_threat?"critical":"low"}>{pct(a.threat_probability)}</strong></div>
      <div className="text-right"><h3>{a.is_threat?"Tehdit":"Normal"}</h3>
        <span className={"badge "+a.risk_level}>{risks[a.risk_level]} risk</span></div>
    </div>
    <p>Skor kalibre edilmemiştir. Kesin saldırı olasılığı vermez.</p>
    <div className="divider">Göreceli katkılar · %0–100</div>
    <p>Yüzde, özelliğin toplam mutlak etki içindeki payıdır. Tehdit skorundan farklıdır.</p>
    {method==="SHAP"&&a.base_value!=null&&<small>Temel değer · {Number(a.base_value).toFixed(6).replace(".",",")}</small>}
    {method==="LIME"&&<small>LIME ağırlıkları yerel bir yaklaşık modele aittir.</small>}
    {parts.map(x=><div className="factor" key={x.feature}>
      <div className="spread"><b>{x.name}</b><span>{displayValue(x.field,x.value)}</span></div>
      <div className={"spread "+(x.sign>0?"critical":x.sign<0?"low":"")}>
        <small>{x.sign>0?"+ Artırır":x.sign<0?"− Azaltır":"Etkisiz"} · {x.raw>0?"+":""}{x.raw.toFixed(4).replace(".",",")}</small>
        <div className="track"><div style={{width:Math.min(x.impact,100)+"%"}}/></div>
        <small>{pct(x.impact/100)}</small>
      </div>
    </div>)}
    <div className="advice"><h2><Lightbulb/>Analist Değerlendirmesi</h2>
      <p>Model kaydı {a.is_threat?"tehdit":"normal"} olarak sınıflandırdı. {dominant.map(x=>x.name+" skoru "+(x.sign>0?"artırdı.":"azalttı.")).join(" ")}</p>
      <p><b>Kural tabanlı öneri · </b>{a.is_threat||a.risk_level!=="low"?
        tips[positive?.feature]||"İlgili oturum kayıtlarını doğrulayın.":"Olağan izlemeyi sürdürün. Beklenmeyen davranışlarda oturum geçmişini inceleyin."}</p>
    </div>
  </section>;
}
