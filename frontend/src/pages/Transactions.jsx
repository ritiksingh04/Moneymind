import { useEffect, useRef, useState } from "react";
import { api, inr } from "../api";
import { Badge, Empty, PageHeader } from "../components/ui.jsx";

const today = () => new Date().toISOString().slice(0, 10);
const blank = () => ({ kind: "expense", description: "", amount: "", date: today(), category: "" });

export default function Transactions() {
  const [rows, setRows] = useState([]);
  const [cats, setCats] = useState({ expense: [], income: [] });
  const [form, setForm] = useState(blank());
  const [suggest, setSuggest] = useState(null);
  const [filter, setFilter] = useState({ kind: "", category: "", q: "" });
  const [msg, setMsg] = useState(null);
  const fileRef = useRef();
  const debounce = useRef();

  const load = () => api.transactions(filter).then(setRows).catch((e) => setMsg({ tone: "error", text: e.message }));

  useEffect(() => { api.categories().then(setCats); }, []);
  useEffect(() => { load(); }, [filter.kind, filter.category]); // eslint-disable-line

  // live AI category preview while typing
  useEffect(() => {
    clearTimeout(debounce.current);
    if (form.kind !== "expense" || form.description.trim().length < 3) { setSuggest(null); return; }
    debounce.current = setTimeout(() => {
      api.previewCategory(form.description, Number(form.amount) || null).then(setSuggest).catch(() => setSuggest(null));
    }, 350);
  }, [form.description, form.kind]); // eslint-disable-line

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const add = async (e) => {
    e.preventDefault();
    try {
      const t = await api.addTransaction({ ...form, amount: Number(form.amount), category: form.category || null });
      setMsg({ tone: "ok", text: `Added "${t.description}" as ${t.category}.` });
      setForm({ ...blank(), kind: form.kind, date: form.date });
      setSuggest(null);
      load();
    } catch (err) {
      setMsg({ tone: "error", text: err.message });
    }
  };

  const recategorise = async (t, category) => {
    await api.updateTransaction(t.id, { category });
    setMsg({ tone: "ok", text: `Got it. Similar "${t.description}" entries will now go to ${category}.` });
    load();
  };

  const remove = async (t) => {
    if (!window.confirm(`Delete "${t.description}"?`)) return;
    await api.deleteTransaction(t.id);
    load();
  };

  const importCsv = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const r = await api.importCsv(file);
      setMsg({ tone: r.errors.length ? "warn" : "ok", text: `Imported ${r.imported} transactions.${r.errors.length ? ` Skipped: ${r.errors.join("; ")}` : ""}` });
      load();
    } catch (err) {
      setMsg({ tone: "error", text: err.message });
    }
    e.target.value = "";
  };

  const total = rows.filter((r) => r.kind === "expense").reduce((s, r) => s + r.amount, 0);

  return (
    <>
      <PageHeader title="Expenses & income" subtitle="Type a description and the AI picks the category. Fix one, and it learns.">
        <input ref={fileRef} type="file" accept=".csv" hidden onChange={importCsv} />
        <button className="btn ghost" onClick={() => fileRef.current.click()}>Import CSV</button>
      </PageHeader>

      <form className="card add-form" onSubmit={add}>
        <div className="segmented">
          {["expense", "income"].map((k) => (
            <button type="button" key={k} className={form.kind === k ? "on" : ""} onClick={() => setForm({ ...form, kind: k, category: "" })}>
              {k === "expense" ? "Expense" : "Income"}
            </button>
          ))}
        </div>
        <input className="grow" placeholder={form.kind === "expense" ? "e.g. Swiggy order, Uber to office" : "e.g. Salary, Freelance project"}
               value={form.description} onChange={set("description")} required maxLength={255} />
        <input type="number" placeholder="Amount ₹" min="0.01" step="0.01" value={form.amount} onChange={set("amount")} required style={{ width: 130 }} />
        <input type="date" value={form.date} onChange={set("date")} required />
        <select value={form.category} onChange={set("category")}>
          <option value="">{form.kind === "expense" ? (suggest ? `AI: ${suggest.category}` : "Auto (AI)") : "Auto"}</option>
          {cats[form.kind].map((c) => <option key={c}>{c}</option>)}
        </select>
        <button className="btn primary">Add</button>
        {suggest && !form.category && (
          <div className="suggest">
            AI suggests <b>{suggest.category}</b>
            {suggest.source === "user" ? " (from your past corrections)" : ` · ${Math.round(suggest.confidence * 100)}% confident`}
          </div>
        )}
      </form>

      {msg && <div className={`alert ${msg.tone}`} onClick={() => setMsg(null)}>{msg.text}</div>}

      <div className="card">
        <div className="filters">
          <select value={filter.kind} onChange={(e) => setFilter({ ...filter, kind: e.target.value })}>
            <option value="">All types</option>
            <option value="expense">Expenses</option>
            <option value="income">Income</option>
          </select>
          <select value={filter.category} onChange={(e) => setFilter({ ...filter, category: e.target.value })}>
            <option value="">All categories</option>
            {[...cats.expense, ...cats.income].map((c) => <option key={c}>{c}</option>)}
          </select>
          <form onSubmit={(e) => { e.preventDefault(); load(); }} className="grow">
            <input placeholder="Search descriptions…" value={filter.q} onChange={(e) => setFilter({ ...filter, q: e.target.value })} />
          </form>
          <span className="muted">Spending shown: <b>{inr(total)}</b></span>
        </div>
        {rows.length === 0 ? (
          <Empty>No transactions match.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Date</th><th>Description</th><th>Category</th><th className="num">Amount</th><th /></tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id}>
                    <td className="muted">{new Date(t.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}</td>
                    <td>{t.description}</td>
                    <td>
                      <select className="inline" value={t.category} onChange={(e) => recategorise(t, e.target.value)}>
                        {(cats[t.kind] || []).map((c) => <option key={c}>{c}</option>)}
                      </select>
                      {t.category_source === "ai" && t.category_confidence !== null && <Badge tone="ai">AI {Math.round(t.category_confidence * 100)}%</Badge>}
                      {t.category_source === "llm" && <Badge tone="ai">LLM</Badge>}
                      {t.category_source === "user" && <Badge>You</Badge>}
                    </td>
                    <td className={"num " + (t.kind === "income" ? "pos" : "")}>{t.kind === "income" ? "+" : ""}{inr(t.amount, 2)}</td>
                    <td className="num"><button className="icon-btn" title="Delete" onClick={() => remove(t)}>✕</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="muted small">CSV import format: <code>date,description,amount</code>. Negative amounts are treated as income.</p>
      </div>
    </>
  );
}
