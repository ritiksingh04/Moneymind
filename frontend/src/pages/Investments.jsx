import { useEffect, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { api, inr, pct } from "../api";
import { COLORS, Empty, PageHeader, Stat } from "../components/ui.jsx";

const INSTRUMENTS = {
  equity: ["stock", "mutual_fund", "elss", "etf"],
  debt: ["ppf", "epf", "nps", "fd", "tax_saver_fd", "bond", "debt_fund", "liquid_fund"],
  gold: ["sgb", "gold_etf", "physical_gold"],
  cash: ["savings", "liquid_fund"],
  real_estate: ["property", "reit"],
};
const blank = { name: "", asset_class: "equity", instrument: "mutual_fund", units: "", buy_price: "", current_price: "", buy_date: "" };
const NAMES = {
  elss: "ELSS", etf: "ETF", ppf: "PPF", epf: "EPF", nps: "NPS", fd: "FD", tax_saver_fd: "Tax-saver FD",
  sgb: "Sovereign Gold Bond", gold_etf: "Gold ETF", reit: "REIT", real_estate: "Real Estate",
};
const label = (s) => NAMES[s] || s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

export default function Investments() {
  const [holdings, setHoldings] = useState([]);
  const [recs, setRecs] = useState(null);
  const [form, setForm] = useState(blank);
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");

  const load = () => Promise.all([api.holdings(), api.recommendations()]).then(([h, r]) => { setHoldings(h); setRecs(r); });
  useEffect(() => { load().catch((e) => setError(e.message)); }, []);

  const set = (k) => (e) => {
    const v = e.target.value;
    if (k === "asset_class") setForm({ ...form, asset_class: v, instrument: INSTRUMENTS[v][0] });
    else setForm({ ...form, [k]: v });
  };

  const add = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.addHolding({
        ...form,
        units: Number(form.units), buy_price: Number(form.buy_price), current_price: Number(form.current_price || form.buy_price),
        buy_date: form.buy_date || null,
      });
      setForm(blank);
      setShow(false);
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const updatePrice = async (h) => {
    const v = window.prompt(`Current price per unit for ${h.name}`, h.current_price);
    if (v === null || v === "" || Number.isNaN(Number(v))) return;
    await api.updateHolding(h.id, { current_price: Number(v) });
    load();
  };

  const remove = async (h) => {
    if (!window.confirm(`Remove ${h.name}?`)) return;
    await api.deleteHolding(h.id);
    load();
  };

  const s = recs?.summary;
  const alloc = s ? Object.entries(s.allocation).map(([k, v]) => ({ name: label(k), key: k, value: v })) : [];

  return (
    <>
      <PageHeader title="Investments" subtitle="Track your holdings, see your allocation and get rebalancing suggestions.">
        <button className="btn primary" onClick={() => setShow(!show)}>{show ? "Close" : "+ Add holding"}</button>
      </PageHeader>

      {show && (
        <form className="card form-grid" onSubmit={add}>
          <label>Name<input value={form.name} onChange={set("name")} placeholder="e.g. Nifty 50 Index Fund" required /></label>
          <label>Asset class
            <select value={form.asset_class} onChange={set("asset_class")}>
              {Object.keys(INSTRUMENTS).map((k) => <option key={k} value={k}>{label(k)}</option>)}
            </select>
          </label>
          <label>Instrument
            <select value={form.instrument} onChange={set("instrument")}>
              {INSTRUMENTS[form.asset_class].map((k) => <option key={k} value={k}>{label(k)}</option>)}
            </select>
          </label>
          <label>Units<input type="number" step="any" min="0" value={form.units} onChange={set("units")} required /></label>
          <label>Buy price / unit<input type="number" step="any" min="0" value={form.buy_price} onChange={set("buy_price")} required /></label>
          <label>Current price / unit<input type="number" step="any" min="0" value={form.current_price} onChange={set("current_price")} placeholder="same as buy" /></label>
          <label>Buy date<input type="date" value={form.buy_date} onChange={set("buy_date")} /></label>
          <div className="form-actions"><button className="btn primary">Save holding</button></div>
          {error && <div className="alert error">{error}</div>}
        </form>
      )}

      {s && (
        <div className="grid stats">
          <Stat label="Invested" value={inr(s.invested)} />
          <Stat label="Current value" value={inr(s.current_value)} />
          <Stat label="Total returns" value={inr(s.gain)} tone={s.gain < 0 ? "neg" : "pos"} sub={pct(s.gain_pct)} />
          <Stat label="Best performer" value={s.best?.name || "-"} sub={s.best ? pct(s.best.gain_pct) : ""} />
        </div>
      )}

      <div className="grid two">
        <div className="card">
          <h3>Allocation vs target</h3>
          {alloc.length ? (
            <div className="pie-wrap">
              <ResponsiveContainer width="50%" height={220}>
                <PieChart>
                  <Pie data={alloc} dataKey="value" nameKey="name" innerRadius={50} outerRadius={90} paddingAngle={2}>
                    {alloc.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Pie>
                  <Tooltip formatter={(v) => pct(v)} />
                </PieChart>
              </ResponsiveContainer>
              <ul className="legend-list">
                {Object.entries(recs.target_allocation).map(([k, target]) => {
                  const i = alloc.findIndex((a) => a.key === k);
                  return (
                    <li key={k}>
                      <span className="dot" style={{ background: i >= 0 ? COLORS[i % COLORS.length] : "var(--line)" }} />
                      <span className="grow">{label(k)}</span>
                      <span>{pct(s.allocation[k] || 0, 0)} <span className="muted">/ {pct(target, 0)}</span></span>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : <Empty>Add holdings to see your allocation.</Empty>}
          <p className="muted small">The target is based on your age and risk appetite. Change them in your profile.</p>
        </div>
        <div className="card">
          <h3>Recommendations</h3>
          {recs?.recommendations.length ? (
            <ul className="rec-list">
              {recs.recommendations.map((r, i) => (
                <li key={i} className={`rec ${r.priority}`}><b>{r.title}</b><p>{r.detail}</p></li>
              ))}
            </ul>
          ) : <p className="muted">Your portfolio looks balanced for your profile.</p>}
          <p className="muted small">These are educational suggestions, not financial advice.</p>
        </div>
      </div>

      <div className="card">
        <h3>Holdings</h3>
        {holdings.length === 0 ? <Empty>No holdings yet.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Name</th><th>Type</th><th className="num">Units</th><th className="num">Invested</th><th className="num">Value</th><th className="num">Returns</th><th /></tr>
              </thead>
              <tbody>
                {holdings.map((h) => (
                  <tr key={h.id}>
                    <td><b>{h.name}</b></td>
                    <td className="muted">{label(h.instrument)}</td>
                    <td className="num">{h.units.toLocaleString("en-IN")}</td>
                    <td className="num">{inr(h.invested)}</td>
                    <td className="num"><button className="link" title="Update current price" onClick={() => updatePrice(h)}>{inr(h.current_value)}</button></td>
                    <td className={"num " + (h.gain < 0 ? "neg" : "pos")}>{inr(h.gain)} <span className="small">({pct(h.gain_pct)})</span></td>
                    <td className="num"><button className="icon-btn" title="Remove" onClick={() => remove(h)}>✕</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="muted small">Click a value to update its current price.</p>
      </div>
    </>
  );
}
