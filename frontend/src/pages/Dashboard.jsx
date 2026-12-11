import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, inr, pct } from "../api";
import { useAuth } from "../App.jsx";
import { COLORS, Empty, PageHeader, Stat } from "../components/ui.jsx";

const monthLabel = (m) => new Date(m + "-01").toLocaleString("en-IN", { month: "short" });

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [recs, setRecs] = useState(null);
  const [llm, setLlm] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.insights(), api.recommendations(), api.health()])
      .then(([i, r, h]) => { setData(i); setRecs(r); setLlm(h.llm); })
      .catch((e) => setError(e.message));
  }, []);

  const loadAi = async () => {
    setAiLoading(true);
    try {
      const i = await api.insights(true);
      setData(i);
    } catch (e) {
      setError(e.message);
    } finally {
      setAiLoading(false);
    }
  };

  if (error) return <div className="alert error">{error}</div>;
  if (!data) return <div className="muted">Loading your dashboard…</div>;

  const cur = data.months[data.months.length - 1];
  const p = data.portfolio;
  const hasData = data.months.length > 0;

  return (
    <>
      <PageHeader title={`Hi ${user.name.split(" ")[0]}`} subtitle="Here's where your money stands this month.">
        <Link className="btn primary" to="/transactions">+ Add expense</Link>
      </PageHeader>

      <div className="grid stats">
        <Stat label="Spent this month" value={inr(data.current_month_expense)} sub={cur ? `Income ${inr(cur.income)}` : "No entries yet"} />
        <Stat label="Saved this month" value={inr(cur?.savings ?? 0)} tone={cur && cur.savings < 0 ? "neg" : "pos"}
              sub={data.savings_rate !== null ? `${pct(data.savings_rate, 0)} savings rate (6 mo)` : ""} />
        <Stat label="Portfolio value" value={inr(p.current_value)} sub={p.count ? `${p.count} holdings` : "No holdings yet"} />
        <Stat label="Portfolio returns" value={inr(p.gain)} tone={p.gain < 0 ? "neg" : "pos"} sub={p.invested ? pct(p.gain_pct) : ""} />
      </div>

      {!hasData ? (
        <Empty>
          No transactions yet. <Link to="/transactions">Add your first expense</Link> or import a bank statement CSV.
        </Empty>
      ) : (
        <div className="grid two">
          <div className="card">
            <h3>Income vs spending</h3>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.months.map((m) => ({ ...m, label: monthLabel(m.month) }))} barGap={2}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--line)" />
                <XAxis dataKey="label" tickLine={false} axisLine={false} />
                <YAxis tickFormatter={(v) => `${Math.round(v / 1000)}k`} tickLine={false} axisLine={false} width={40} />
                <Tooltip formatter={(v) => inr(v)} />
                <Legend />
                <Bar dataKey="income" name="Income" fill="#0f766e" radius={[4, 4, 0, 0]} />
                <Bar dataKey="expense" name="Spending" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="card">
            <h3>Where it went this month</h3>
            {data.current_month_categories.length ? (
              <div className="pie-wrap">
                <ResponsiveContainer width="50%" height={240}>
                  <PieChart>
                    <Pie data={data.current_month_categories} dataKey="amount" nameKey="category" innerRadius={55} outerRadius={95} paddingAngle={2}>
                      {data.current_month_categories.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                    </Pie>
                    <Tooltip formatter={(v) => inr(v)} />
                  </PieChart>
                </ResponsiveContainer>
                <ul className="legend-list">
                  {data.current_month_categories.slice(0, 7).map((c, i) => (
                    <li key={c.category}>
                      <span className="dot" style={{ background: COLORS[i % COLORS.length] }} />
                      <span className="grow">{c.category}</span>
                      <span>{inr(c.amount)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : <Empty>No spending recorded this month.</Empty>}
          </div>
        </div>
      )}

      <div className="grid two">
        <div className="card">
          <div className="card-head">
            <h3>Insights</h3>
            {llm && (
              <button className="btn ghost small" onClick={loadAi} disabled={aiLoading}>
                {aiLoading ? "Thinking…" : "✨ AI summary"}
              </button>
            )}
          </div>
          {data.ai_summary && <div className="ai-box">{data.ai_summary}</div>}
          {data.observations.length ? (
            <ul className="insight-list">{data.observations.map((o, i) => <li key={i}>{o}</li>)}</ul>
          ) : <p className="muted">Add a few weeks of transactions to see trends.</p>}
          {data.anomalies.length > 0 && (
            <>
              <h4>Unusual spends</h4>
              <ul className="insight-list warn">
                {data.anomalies.map((a) => (
                  <li key={a.id}>{a.description}: <b>{inr(a.amount)}</b> on {a.date}, while your usual {a.category} spend is around {inr(a.typical)}</li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div className="card">
          <div className="card-head">
            <h3>Recommendations</h3>
            <Link to="/investments" className="link">Portfolio →</Link>
          </div>
          {recs?.recommendations.length ? (
            <ul className="rec-list">
              {recs.recommendations.slice(0, 4).map((r, i) => (
                <li key={i} className={`rec ${r.priority}`}>
                  <b>{r.title}</b>
                  <p>{r.detail}</p>
                </li>
              ))}
            </ul>
          ) : <p className="muted">Add your investments to get personalised suggestions.</p>}
        </div>
      </div>
    </>
  );
}
