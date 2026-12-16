import {useRef,useState} from "react";
import {Activity,ArrowRight,Search,X} from "lucide-react";
import {risks,pct,versionOf,sourceOf} from "./shared";
import XaiExplanationPanel from "./XaiExplanationPanel";
import {fetchLogDetail} from "../services/api";

export default function ThreatLogsTable({data, filters, update, more, unauthorized}){
  const [detail,setDetail]=useState(null);
  const [error,setError]=useState("");
  const dialog=useRef();
  function show(row){
    setError("");
    setDetail(row);
    dialog.current.showModal();
  }
  async function search(e){
    e.preventDefault();
    try { show(await fetchLogDetail(e.currentTarget.elements.record.value)); }
    catch(err){
      if(err.status===401) unauthorized();
      else setError(err.status===404?"Bu numarayla bir analiz bulunamadı.":"Analiz alınamadı. Tekrar deneyin.");
    }
  }
  if(!data) return <p role="status">Kayıtlar bekleniyor…</p>;
  return <section className="panel history">
    <div className="spread flex-wrap">
      <h2>{more?"Son analizler":"Analiz kayıtları"} <small>{data.total} kayıt</small></h2>
      {more?<button className="link" onClick={more}>Tümünü gör <ArrowRight/></button>:
        <form className="actions" onSubmit={search}>
          <input aria-label="Analiz numarası" name="record" required type="number" min="1" max="2147483647" placeholder="Analiz no."/>
          <button><Search/>Detay bul</button>
        </form>}
    </div>
    {!more&&<div className="actions mt-4">
      <select aria-label="Karar" value={filters.prediction} onChange={e=>update({...filters,page:1,prediction:e.target.value})}>
        <option value="">Tüm kararlar</option><option value="benign">Normal</option><option value="threat">Tehdit</option>
      </select>
      <select aria-label="Risk seviyesi" value={filters.riskLevel} onChange={e=>update({...filters,page:1,riskLevel:e.target.value})}>
        <option value="">Tüm riskler</option>
        {Object.entries(risks).map(([k,v])=><option key={k} value={k}>{v}</option>)}
      </select>
      <button onClick={()=>update({...filters,page:1,riskLevel:"",prediction:""})}>Sıfırla</button>
    </div>}
    {error&&<p role="alert">{error}</p>}
    <div className="scroll"><table>
      <thead><tr>{["Analiz","Tarih","Kaynak","Model","Yöntem","Karar","Skor","Risk",""].map(v=><th key={v}>{v}</th>)}</tr></thead>
      <tbody>{data.items.slice(0,more?5:data.items.length).map(row=>
        <tr key={row.id} onClick={()=>show(row)}>
          <td>#{row.id}</td><td>{new Date(row.created_at).toLocaleString("tr-TR",{dateStyle:"short",timeStyle:"short"})}</td>
          <td>{sourceOf(row)}</td><td>{versionOf(row)}</td><td>{row.explanation_method.toUpperCase()}</td>
          <td className={row.is_threat?"critical":"low"}>{row.is_threat?"Tehdit":"Normal"}</td>
          <td>{pct(row.threat_probability)}</td><td><span className={"badge "+row.risk_level}>{risks[row.risk_level]}</span></td>
          <td><button className="link" aria-label={"Analiz #"+row.id+" ayrıntıları"}><ArrowRight/></button></td>
        </tr>)}</tbody>
    </table></div>
    {!data.items.length&&<p className="py-4">Bu görünümde analiz bulunamadı.</p>}
    {!more&&<div className="spread mt-4">
      <button disabled={data.page<=1} onClick={()=>update({...filters,page:data.page-1})}>Önceki</button>
      <span>{data.page} / {data.pages||1}</span>
      <button disabled={data.page>=data.pages} onClick={()=>update({...filters,page:data.page+1})}>Sonraki</button>
    </div>}
    <dialog ref={dialog} className="analysisDetail" aria-labelledby="detailTitle" onClose={()=>setDetail(null)}>
      <div className="detailHeader spread">
        <h2 id="detailTitle"><Activity/>Analiz #{detail?.id}</h2>
        <button className="close" aria-label="Kapat" onClick={()=>dialog.current.close()}><X/></button>
      </div>
      {detail&&<div className="detailBody" tabIndex={0} aria-label="Analiz içeriği">
        <XaiExplanationPanel analysis={detail} showTitle={false}/>
      </div>}
    </dialog>
  </section>;
}
