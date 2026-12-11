import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../App.jsx";

export default function Login() {
  const { login } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "", age: "", risk_profile: "moderate" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res =
        mode === "login"
          ? await api.login(form.email, form.password)
          : await api.register({ ...form, age: form.age ? Number(form.age) : null });
      login(res.access_token, res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-hero">
        <div className="brand big">
          <span className="brand-mark">₹</span>
          <span>MoneyMind</span>
        </div>
        <h1>Your money, understood.</h1>
        <p>Track expenses with AI categorisation, monitor your investments, and turn your Form 16 into a draft ITR in minutes.</p>
        <ul className="hero-points">
          <li>Expenses sorted into categories automatically, and it learns from your corrections</li>
          <li>Portfolio tracking with allocation-based recommendations</li>
          <li>Form 16 OCR → old vs new regime comparison → draft ITR-1</li>
        </ul>
      </div>
      <form className="card auth-card" onSubmit={submit}>
        <h2>{mode === "login" ? "Welcome back" : "Create your account"}</h2>
        {mode === "register" && (
          <label>
            Name
            <input value={form.name} onChange={set("name")} required />
          </label>
        )}
        <label>
          Email
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>
          Password
          <input type="password" value={form.password} onChange={set("password")} required minLength={8}
                 autoComplete={mode === "login" ? "current-password" : "new-password"} />
        </label>
        {mode === "register" && (
          <div className="row">
            <label>
              Age
              <input type="number" min="16" max="100" value={form.age} onChange={set("age")} />
            </label>
            <label>
              Risk appetite
              <select value={form.risk_profile} onChange={set("risk_profile")}>
                <option value="conservative">Conservative</option>
                <option value="moderate">Moderate</option>
                <option value="aggressive">Aggressive</option>
              </select>
            </label>
          </div>
        )}
        {error && <div className="alert error">{error}</div>}
        <button className="btn primary full" disabled={busy}>
          {busy ? "Please wait…" : mode === "login" ? "Log in" : "Sign up"}
        </button>
        <p className="muted center">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </form>
    </div>
  );
}
