import { useCallback, useEffect, useState } from "react";
import Performance from "./components/Performance";
import Sample from "./components/Sample";
import Header from "./components/Header";
import LoginScreen from "./components/LoginScreen";
import SummaryCards from "./components/SummaryCards";
import LogAnalyzerForm from "./components/LogAnalyzerForm";
import XaiExplanationPanel from "./components/XaiExplanationPanel";
import ThreatLogsTable from "./components/ThreatLogsTable";
import { INITIAL_LOG_STATE } from "./constants/features";
import {
  checkHealth, fetchMetrics, fetchSamples, analyzeSample,
  clearCsrfToken,
  fetchCurrentUser,
  fetchLogs,
  loginAnalyst,
  logoutAnalyst,
  predictThreat,
} from "./services/api";

export default function App() {
  const [page,setPage] = useState("Genel Bakış");
  const [metrics,setMetrics] = useState(null);
  const [message,setMessage] = useState("");
  const [samples,setSamples] = useState([]);
  const [compact,setCompact] = useState(false);
  const [logError,setLogError] = useState("");
  const sql = page==="PostgreSQL Analizi";
  const home = page==="Genel Bakış";
  const history = page==="Geçmiş Analizler";
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [authError, setAuthError] = useState("");
  const [isLoggingIn, setIsLoggingIn] = useState(false);

  const [health, setHealth] = useState(null);
  const [formData, setFormData] = useState(INITIAL_LOG_STATE);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [backendFieldErrors, setBackendFieldErrors] = useState({});

  const [selectedAnalysis, setSelectedAnalysis] = useState(null);
  const [logsData, setLogsData] = useState(null);

  const [filters, setFilters] = useState({
    page: 1,
    perPage: 10,
    prediction: "",
    riskLevel: "",
  });

  const handleUnauthorized = useCallback(() => {
    clearCsrfToken();
    setUser(null);
    setLogsData(null);
    setSelectedAnalysis(null);
    setAuthError("Oturumunuz sona erdi. Lütfen tekrar giriş yapın.");
  }, []);

  const loadHealth = useCallback(async () => {
    try {
      const data = await checkHealth();
      setHealth(data);
    } catch {
      setHealth({ status: "error", database: "unreachable", ml_model_ready: false });
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const sessionInfo = await fetchCurrentUser();
        setUser({ username: sessionInfo.username });
      } catch {
        setUser(null);
      } finally {
        setAuthChecking(false);
      }
    })();
  }, []);

  useEffect(() => {
    if(!user || !(home || history)) return;
    let live=true;
    setLogsData(null);
    setLogError("");
    fetchLogs(home?{perPage:100}:filters).then(data=>{
      if(live) setLogsData(data);
    }).catch(err=>{
      if(!live) return;
      if(err.status===401) handleUnauthorized();
      else setLogError("Kayıtlar alınamadı. Lütfen tekrar deneyin.");
    });
    return ()=>{live=false;};
  },[home,history,user,filters,handleUnauthorized]);

  useEffect(() => {
    if (!user) {
      setMetrics(null);
      setSamples([]);
      setPage("Genel Bakış");
      setFormData(INITIAL_LOG_STATE);
      return;
    }
    if(home) loadHealth();
    let live = true;
    setMessage("");
    const failed = err => {
      if (!live) return;
      if (err.status === 401) handleUnauthorized();
      else setMessage(err.message);
    };
    function refreshModel(){
      fetchMetrics().then(data=>{
        if(!live) return;
        setMetrics(data);
        setSelectedAnalysis(previous=>{
          if(!previous) return null;
          const sameVersion = Boolean(previous.model_run_id) === (data.active_version === "v2");
          return sameVersion && (!previous.model_run_id || previous.model_run_id===data.id) ? previous : null;
        });
      }).catch(err=>{
        if(live) setMetrics(null);
        failed(err);
      });
    }
    refreshModel();
    window.addEventListener("focus",refreshModel);
    if(sql) fetchSamples().then(data => live && setSamples(data.items)).catch(failed);
    return () => { live = false; window.removeEventListener("focus",refreshModel); };
  }, [user, handleUnauthorized, loadHealth, page]);

  const handleLogin = async (credentials) => {
    setIsLoggingIn(true);
    setAuthError("");
    try {
      const data = await loginAnalyst(credentials);
      setUser({ username: data.username });
      setFilters({ page: 1, perPage: 10, prediction: "", riskLevel: "" });
    } catch (err) {
      setAuthError(err.status===429?"Çok sayıda giriş denemesi yapıldı. Biraz bekleyin.":err.status===401?"Kullanıcı adı veya parola hatalı.":"Giriş yapılamadı. Servis durumunu kontrol edin.");
    } finally {
      setIsLoggingIn(false);
    }
  };

  const handleLogout = async () => {
    try {
      await logoutAnalyst();
    } catch {
      clearCsrfToken();
    } finally {
      setUser(null);
      setLogsData(null);
      setSelectedAnalysis(null);
      setSubmitError("");
      setBackendFieldErrors({});
      setAuthError("");
    }
  };

  const handleFormChange = (nextFormData) => {
    setSelectedAnalysis(null);
    setFormData(nextFormData);
    if (Object.keys(backendFieldErrors).length > 0) {
      setBackendFieldErrors({});
    }
    if (submitError) {
      setSubmitError("");
    }
  };

  const handleAnalyzeSubmit = async (validatedPayload) => {
    setSelectedAnalysis(null);
    setIsSubmitting(true);
    setSubmitError("");
    setBackendFieldErrors({});
    try {
      const createdEvent = validatedPayload?.sourceId
        ? await analyzeSample(validatedPayload.sourceId, validatedPayload.method)
        : await predictThreat(validatedPayload || formData);
      setSelectedAnalysis(createdEvent);
      setMetrics(current=>current ? {...current,active_version:createdEvent.model_run_id?"v2":"v1"} : null);
      if(window.matchMedia("(max-width:1180px)").matches){
        requestAnimationFrame(()=>document.querySelector(".explanation")?.scrollIntoView());
      }
      setFilters(prev=>({...prev,page:1}));
    } catch (err) {
      if (err.status === 401) {
        handleUnauthorized();
        return;
      }
      setSubmitError(err.status===429 ? "İstek sınırına ulaşıldı. Biraz bekleyip yeniden deneyin." :
        err.status===403 ? "Oturum doğrulanamadı. Lütfen tekrar giriş yapın." :
        err.status===400 ? "Giriş değerlerini kontrol edin." :
        err.status===404 ? "Kaynak kaydı bulunamadı." : "Analiz tamamlanamadı. Bağlantıyı ve servis durumunu kontrol edin.");
      if (err.details) {
        setBackendFieldErrors(err.details);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-400 flex items-center justify-center text-sm">
        Oturum doğrulanıyor...
      </div>
    );
  }

  if (!user) {
    return (
      <LoginScreen
        onLogin={handleLogin}
        error={authError}
        isSubmitting={isLoggingIn}
      />
    );
  }

  function clear(){
    setSelectedAnalysis(null);
    setSubmitError("");
    setBackendFieldErrors({});
  }
  function navigate(name){
    if(isSubmitting||name===page) return;
    clear();
    setLogsData(null);
    setLogError("");
    setPage(name);
    window.scrollTo(0,0);
  }
  const title=sql?"Veri Tabanı Üzerinden Tehdit Analizi":page;
  return <div className={compact?"workspace compact":"workspace"}>
    <Header current={page} navigate={navigate} compact={compact} toggle={()=>setCompact(!compact)}
      onLogout={handleLogout} busy={isSubmitting}/>
    <main>
      <header className="spread flex-wrap">
        <div><h1>{title}</h1>
          <p>{home?"Analiz geçmişi ve sistem sağlığı":history?"Kayıtları filtreleyin veya analiz numarasıyla ayrıntıları açın.":"Sentetik veri · Model skoru kesin saldırı olasılığı değildir."}</p>
        </div>
        {metrics&&<span className="badge low">● Random Forest {metrics.active_version.toUpperCase()} · Aktif</span>}
      </header>
      {message&&<p role="alert">{message}</p>}
      {page==="Model Performansı"&&<Performance data={metrics}/>}
      {home&&<SummaryCards logs={logsData} metrics={metrics} health={health} navigate={navigate}/>}
      {(history||home)&&(logError?<p role="alert">{logError}</p>:
        <ThreatLogsTable key={page} data={logsData} filters={filters} update={setFilters}
          more={home?()=>navigate("Geçmiş Analizler"):null} unauthorized={handleUnauthorized}/>)}
      {(sql||page==="Tehdit Analizi")&&<div className="analysis">
        <div>
          {sql?<Sample items={samples} submit={handleAnalyzeSubmit} busy={isSubmitting} clear={clear}/>:
            <LogAnalyzerForm formData={formData} onChange={handleFormChange} onSubmit={handleAnalyzeSubmit}
              isSubmitting={isSubmitting} backendFieldErrors={backendFieldErrors}/>}
          {submitError&&<p role="alert">{submitError}</p>}
        </div>
        <XaiExplanationPanel analysis={selectedAnalysis} busy={isSubmitting}/>
      </div>}
    </main>
  </div>;
}
