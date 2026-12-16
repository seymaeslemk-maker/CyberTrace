const fields = [["accuracy", "Doğruluk", "Accuracy"], ["precision", "Kesinlik", "Precision"],
  ["recall", "Duyarlılık", "Recall"], ["f1_score", "F1 skoru", "F1 score"]];
const number = n => n.toLocaleString("tr-TR");
const pct = n => "%" + (100 * n).toFixed(2).replace(".", ",");
const panel = "panel";
const meaning = {
  accuracy: "Tüm test kayıtlarında doğru karar oranı.",
  precision: "Alarmlar içinde gerçek tehditlerin payı.",
  recall: "Gerçek tehditlerin yakalanan oranı.",
  f1_score: "Kesinlik ve duyarlılığın harmonik ortalaması.",
  roc_auc: "Farklı eşiklerde sınıfları ayırma gücü (0–1)."
};

export default function Performance({ data }) {
  if (!data) return null;
  const d = data.distribution;
  const total = d.normal + d.threat;
  const pair = data.comparison;
  const [tn, fp, fn, tp] = data.confusion_matrix.flat();
  const old = pair?.v1.confusion_matrix;
  return <div className="space-y-4 text-sm tabular-nums">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div><h2 className="text-xl font-semibold">Random Forest · {data.model_version.toUpperCase()}</h2>
        <p className="text-slate-400 mt-1">Eğitim #{data.id} · {new Date(data.trained_at).toLocaleString("tr-TR")} · {data.dataset_source}</p></div>

    </div>
    <div className="metrics">{[...fields,["roc_auc","ROC-AUC",""]].map(([key, label, en]) =>
      <section className={panel} key={key}><p className="text-slate-300">{label} <span className="text-sm text-slate-400">{en&&"· "+en}</span></p>
        <div className="mt-2 font-semibold text-2xl text-cyan-300">{en?pct(data[key]):data[key].toFixed(4).replace(".",",")}</div><small>{meaning[key]}</small></section>)}</div>
    <div className="grid lg:grid-cols-2 gap-4">
      <section className={panel}>
        <h3 className="font-semibold text-base">Karışıklık matrisi · V2</h3>
        <p className="text-slate-400 mt-1">Satırlar gerçek sınıfı, sütunlar tahmini gösterir.</p>
        <table className="w-full text-center mt-3 border-separate border-spacing-1">
          <thead className="text-slate-400"><tr><th></th><th>Normal</th><th>Tehdit</th></tr></thead>
          <tbody>{[[tn,fp],[fn,tp]].map((row,i)=><tr key={i}><th className="text-left">{i ? "Tehdit" : "Normal"}</th>
            {row.map((value,j)=><td key={j} className={"rounded-lg py-4 " + (i===j ? "bg-teal-400/10 text-teal-300" : "bg-amber-400/10 text-amber-300")}>
              <b className="text-xl">{value}</b><br/>{[["Doğru normal · TN","Yanlış alarm · FP"],["Kaçırılan · FN","Doğru tehdit · TP"]][i][j]}</td>)}</tr>)}</tbody>
        </table>
      </section>
      <section className={panel}>
        <h3 className="font-semibold text-base">Ortak test kümesi · %0–100 · {number(data.test_size)} kayıt</h3>
        {pair ? <>
          <div className="flex gap-5 mt-1 mb-4"><span className="text-slate-400">● V1</span><span className="text-cyan-300">● V2</span></div>
          {fields.map(([key,label])=><div key={key} className="flex items-center mb-2 gap-3 text-sm">
            <span className="w-20 text-slate-300">{label}</span>
            <div className="flex-1">{["v1","v2"].map(v=><div className="flex items-center gap-2" key={v}>
              <div className="flex-1 bg-slate-800 rounded"><div style={{width:pair[v][key]*100+"%"}} className={"h-1.5 rounded "+(v==="v1"?"bg-slate-400":"bg-cyan-400")}/></div>
              <span className="w-14 text-right">{pct(pair[v][key])}</span></div>)}</div></div>)}
          <p className="text-amber-200 text-sm leading-5">V2 ile yanlış alarm sayısı {old[0][1]} → {fp} {fp < old[0][1] ? "(azaldı)" : ""}. Kaçırılan tehdit sayısı {old[1][0]} → {fn} {fn > old[1][0] ? "(arttı)" : ""}.</p>
        </> : <p>Ortak değerlendirme bulunamadı.</p>}
      </section>
      <section className={panel}>
        <h3 className="font-semibold">Sentetik veri dağılımı · {number(total)} kayıt</h3>
        <div className="my-4 bg-amber-400 h-3 rounded overflow-hidden"><div style={{width:(total ? 100*d.normal/total : 0)+"%"}} className="bg-teal-400 h-full"/></div>
        <div className="flex justify-between"><span className="text-teal-300">Normal · {number(d.normal)}</span><span className="text-amber-300">Tehdit · {number(d.threat)}</span></div>
      </section>
      <dl className={panel+" grid grid-cols-2 gap-3"}>{[["Eğitim kaydı",number(data.train_size)],["Test kaydı",number(data.test_size)],["SQL ile veri çekme",number(data.sql_fetch_ms)+" ms"],["Model eğitimi",number(data.training_duration_ms)+" ms"]].map(([key,value])=>
        <div key={key}><dt className="text-slate-400 text-sm">{key}</dt><dd className="font-semibold">{value}</dd></div>)}</dl>
    </div>
  </div>;
}
