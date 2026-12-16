import { ScanLine } from "lucide-react";

export const risks={low:"Düşük", medium:"Orta", high:"Yüksek", critical:"Kritik"};
export const pct=n=>"%"+(n*100).toFixed(2).replace(".",",");
export const versionOf=row=>row.model_run_id ? "V2" : "V1";
export const sourceOf=row=>row.source_log_id ? "PostgreSQL #"+row.source_log_id : "Manuel";
export const displayValue=(field,value)=>field?.type==="boolean"?(Number(value)?"Evet":"Hayır"):String(value??"—").replace(".",",")+" "+(field?.unit||"");

export function Methods({method, change, busy, sql}){
  return <>
    <div className="divider">Açıklama yöntemi</div>
    <div className="actions methods">
      {[["shap","Özelliklerin skora katkısı"],["lime","Yerel modelin ağırlıkları"]].map(([key,text])=>
        <button key={key} type="button" aria-pressed={method===key} onClick={()=>change(key)}>
          {key.toUpperCase()}<small>{text}</small>
        </button>)}
    </div>
    <button type="submit" className="primary w-full mt-4" disabled={busy}><ScanLine/>
      {busy?"Analiz ediliyor…":sql?"Kaydı analiz et":"Analiz et"}
    </button>
  </>;
}
