import {useState} from "react";
import {Database} from "lucide-react";
import {FEATURE_FIELDS} from "../constants/features";
import {Methods,displayValue} from "./shared";

export default function Sample({items,submit,busy,clear}){
  const [id,setId]=useState("");
  const [query,setQuery]=useState("");
  const [method,setMethod]=useState("shap");
  const choices=items.filter(x=>!query||String(x.id)===query);
  const row=choices.find(x=>String(x.id)===id)||choices[0];
  function select(next){ clear(); setId(next); }
  return <form className="panel" onSubmit={e=>{e.preventDefault(); if(row) submit({sourceId:row.id,method});}}>
    <fieldset disabled={busy}>
      <h2><Database/>Kaynak seçimi</h2>
      <p className="mt-2">network_logs · V2 test kümesi · Listelenen {items.length} kayıt içinde arama</p>
      <div className="fields my-4">
        <label>Kayıt numarası<input type="search" inputMode="numeric" placeholder="Örn. 2" value={query} onChange={e=>{setQuery(e.target.value.trim()); select("");}}/></label>
        <label>Kaynak kaydı<select value={row?.id||""} onChange={e=>select(e.target.value)}>
          {choices.map(x=><option key={x.id} value={x.id}>#{x.id} · {x.features.unique_dst_ports} port</option>)}
        </select></label>
      </div>
      {!row?<p role="status">Bu listede eşleşen kayıt yok.</p>:<>
        <h3>PostgreSQL · #{row.id}</h3>
        {FEATURE_FIELDS.map(f=><div key={f.key} className="spread service">
          <span>{f.label}</span><b>{displayValue(f,row.features[f.key])}</b>
        </div>)}
        <p className="mt-3">Sunucu sekiz özelliği doğrudan okur. Gerçek sınıf modele gönderilmez. Sonuç analiz geçmişine kaydedilir.</p>
        <Methods sql method={method} busy={busy} change={v=>{clear();setMethod(v);}}/>
      </>}
    </fieldset>
  </form>;
}
