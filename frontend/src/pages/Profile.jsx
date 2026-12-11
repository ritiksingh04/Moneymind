import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../App.jsx";
import { PageHeader } from "../components/ui.jsx";

export default function Profile() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ name: user.name, age: user.age ?? "", risk_profile: user.risk_profile });
  const [msg, setMsg] = useState(null);

  const save = async (e) => {
    e.preventDefault();
    try {
      const u = await api.updateMe({ ...form, age: form.age ? Number(form.age) : null });
      setUser(u);
      setMsg({ tone: "ok", text: "Profile saved." });
    } catch (err) {
      setMsg({ tone: "error", text: err.message });
    }
  };

  return (
    <>
      <PageHeader title="Profile" subtitle={user.email} />
      <form className="card form-grid narrow" onSubmit={save}>
        <label>Name<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></label>
        <label>Age<input type="number" min="16" max="100" value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value })} /></label>
        <label>Risk appetite
          <select value={form.risk_profile} onChange={(e) => setForm({ ...form, risk_profile: e.target.value })}>
            <option value="conservative">Conservative</option>
            <option value="moderate">Moderate</option>
            <option value="aggressive">Aggressive</option>
          </select>
        </label>
        <p className="muted small">Age and risk appetite set your target asset allocation, and age sets the old-regime tax slabs for senior citizens.</p>
        <div className="form-actions"><button className="btn primary">Save</button></div>
        {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      </form>
    </>
  );
}
