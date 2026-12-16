import { Brand } from "./Header";
import { useState } from "react";
import { ShieldCheck, Lock, User, Eye, EyeOff, LogIn } from "lucide-react";

export default function LoginScreen({ onLogin, error, isSubmitting }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [localError, setLocalError] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setLocalError("Lütfen kullanıcı adı ve parola alanlarını doldurun.");
      return;
    }
    setLocalError("");
    onLogin({ username: username.trim(), password });
  };

  const displayError = localError || error;

  return (
    <main className="login">
      <section className="panel">
        <Brand/>
        <p className="mt-3">Açıklanabilir Yapay Zekâ Destekli Siber Tehdit ve Davranış Analiz Platformu</p>
        <h2 className="divider">Analist girişi</h2>
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div>
            <label
              htmlFor="login-username"
              className="block text-sm font-medium text-slate-300 mb-1.5"
            >
              Kullanıcı Adı
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="login-username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => {
                  setLocalError("");
                  setUsername(e.target.value);
                }}
                placeholder="Kullanıcı adınızı girin"
                className="w-full rounded-lg bg-slate-950 border border-slate-800 pl-9 pr-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="login-password"
              className="block text-sm font-medium text-slate-300 mb-1.5"
            >
              Parola
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                value={password}
                onChange={(e) => {
                  setLocalError("");
                  setPassword(e.target.value);
                }}
                placeholder="••••••••"
                className="w-full rounded-lg bg-slate-950 border border-slate-800 pl-9 pr-10 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Parolayı gizle" : "Parolayı göster"}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
              >
                {showPassword ? (
                  <EyeOff className="w-4 h-4" />
                ) : (
                  <Eye className="w-4 h-4" />
                )}
              </button>
            </div>
          </div>

          {displayError && (
            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-3 py-2 text-sm text-rose-300">
              {displayError}
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold bg-cyan-500 hover:bg-cyan-400 disabled:opacity-60 text-slate-950 transition shadow-sm shadow-cyan-500/20"
          >
            <LogIn className="w-4 h-4" />
            {isSubmitting ? "Giriş Yapılıyor..." : "Giriş Yap"}
          </button>
        </form>

        <p className="secure"><ShieldCheck/>Oturumunuz HttpOnly çerezi ve CSRF doğrulamasıyla korunur.</p>
      </section>
      <footer>CyberTrace | 2026</footer>
    </main>
  );
}
