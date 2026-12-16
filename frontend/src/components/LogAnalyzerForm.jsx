import { useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import { Methods } from "./shared";
import {
  ATTACK_SAMPLE_PRESET,
  FEATURE_FIELDS,
  NORMAL_SAMPLE_PRESET,
} from "../constants/features";
import { validateLogForm } from "../utils/validation";

export default function LogAnalyzerForm({
  formData,
  onChange,
  onSubmit,
  isSubmitting,
  error,
  backendFieldErrors,
}) {
  const [fieldErrors, setFieldErrors] = useState({});

  const clearFieldError = (errorKey) => {
    setFieldErrors((prev) => {
      if (!prev[errorKey]) return prev;
      const next = { ...prev };
      delete next[errorKey];
      return next;
    });
  };

  const handleIpChange = (field, value) => {
    clearFieldError(field);
    onChange({ ...formData, [field]: value });
  };

  const handleMethodChange = (method) => {
    clearFieldError("explanation_method");
    onChange({ ...formData, explanation_method: method });
  };

  const handleFeatureChange = (key, value, type) => {
    clearFieldError(`features.${key}`);
    const parsed = type === "boolean" ? Number(value) : value;
    onChange({
      ...formData,
      features: {
        ...formData.features,
        [key]: parsed,
      },
    });
  };

  const applyPreset = (preset) => {
    setFieldErrors({});
    onChange({
      ...formData,
      source_ip: preset.source_ip,
      destination_ip: preset.destination_ip,
      features: { ...preset.features },
    });
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    const { isValid, errors, cleanedPayload } = validateLogForm(formData);
    if (!isValid) {
      setFieldErrors(errors);
      return;
    }
    setFieldErrors({});
    onSubmit(cleanedPayload);
  };

  const mergedErrors = { ...backendFieldErrors, ...fieldErrors };

  // V2 eğitim kümesinden üç sentetik örnek, FEATURE_FIELDS sırasıyla.
  const sample = values => ({
    ...NORMAL_SAMPLE_PRESET,
    features:Object.fromEntries(FEATURE_FIELDS.map((f,i)=>[f.key,values[i]]))
  });
  const presets = {
    Normal:NORMAL_SAMPLE_PRESET, Saldırı:ATTACK_SAMPLE_PRESET,
    "Brute Force":sample([18,120.18,32.58,368.07,11.7,6,0,0]),
    "Port Tarama":sample([6,128.41,365.09,308.94,1.24,120,1,0]),
    "Veri Sızdırma":sample([2,20.71,4772.16,1144.7,184.12,8,1,1])
  };
  const hints=["Başarısız oturum açma sayısı","Dakikadaki toplam istek","Saniyedeki kilobit miktarı",
    "Paket başına ortalama bayt","Oturumun toplam süresi","Farklı hedef portların sayısı",
    "Beklenmeyen port kullanıldı mı?","Çalışma saatleri dışında mı?"];
  const warning=key=>mergedErrors[key]&&<small role="alert">{String(mergedErrors[key])}</small>;
  return <form onSubmit={handleFormSubmit} noValidate className="panel">
    <fieldset disabled={isSubmitting}>
      <h2><SlidersHorizontal/>Manuel giriş</h2>
      <p className="my-3">Sentetik örnekler formu doldurur. Model yalnızca normal veya tehdit kararı verir.</p>
      <div className="actions presets">{Object.entries(presets).map(([label,preset])=>
        <button key={label} type="button" onClick={()=>applyPreset(preset)}>{label}</button>)}</div>
      <div className="divider">Bağlantı ve ağ özellikleri</div>
      <div className="fields">
        {["source_ip","destination_ip"].map((key,i)=><label key={key}>{i?"Hedef IP":"Kaynak IP"}
          <input value={formData[key]} onChange={e=>handleIpChange(key,e.target.value)}/>{warning(key)}
        </label>)}
        {FEATURE_FIELDS.map((f,i)=>{
          const props={value:formData.features[f.key],onChange:e=>handleFeatureChange(f.key,e.target.value,f.type)};
          return <label key={f.key}>{f.label}
            {f.type==="boolean"?<select {...props}><option value={0}>Hayır</option><option value={1}>Evet</option></select>:
              <div className="unit"><input type="number" min={0} step={f.step} {...props}/><span>{f.unit}</span></div>}
            <small>{hints[i]}</small>{warning("features."+f.key)}
          </label>;
        })}
      </div>
      <Methods method={formData.explanation_method} change={handleMethodChange} busy={isSubmitting}/>
    </fieldset>
  </form>;
}
