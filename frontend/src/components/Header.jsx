import { BookOpen, LayoutDashboard, ScanLine, Database, History, ChartNoAxesCombined, LogOut, PanelLeftClose, PanelLeftOpen, ShieldCheck } from "lucide-react";

const pages = [
  ["Genel Bakış", LayoutDashboard], ["Tehdit Analizi", ScanLine],
  ["PostgreSQL Analizi", Database], ["Geçmiş Analizler", History],
  ["Model Performansı", ChartNoAxesCombined],
];

export function Brand(){
  return <div className="brand"><ShieldCheck size={32}/><span>Cyber<b>Trace</b></span></div>;
}

export default function Header({current, navigate, compact, toggle, onLogout, busy}){
  return <aside>
    <Brand/>
    <button className="collapseBtn" onClick={toggle} aria-label={compact?"Menüyü genişlet":"Menüyü daralt"}>
      {compact?<PanelLeftOpen/>:<PanelLeftClose/>}
    </button>
    <nav aria-label="Ana menü">{pages.map(([name,Icon])=>
      <button key={name} aria-label={name} title={name} disabled={busy}
        onClick={()=>navigate(name)} aria-current={current===name?"page":undefined}>
        <Icon/><span>{name}</span>
      </button>)}</nav>
    <a className="docsLink" href="/apidocs/" target="_blank" rel="noopener noreferrer"
      title="Swagger UI (yeni sekme)" aria-label="Swagger UI (yeni sekme)">
      <BookOpen/><span>Swagger UI</span>
    </a>
    <button aria-label="Çıkış yap" title="Çıkış yap" className="out" disabled={busy} onClick={onLogout}>
      <LogOut/><span>Çıkış yap</span>
    </button>
  </aside>
}
