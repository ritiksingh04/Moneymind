import { useState } from "react";
import { api, inr } from "../api";
import { Badge, PageHeader } from "../components/ui.jsx";

const FIELDS = [
  ["Employee", [
    ["employee_name", "Employee name", "text"],
    ["employee_pan", "PAN", "text"],
    ["employer_name", "Employer", "text"],
    ["employer_tan", "Employer TAN", "text"],
    ["assessment_year", "Assessment year", "text"],
  ]],
  ["Salary", [
    ["gross_salary", "Gross salary"],
    ["exempt_allowances", "Exempt allowances (HRA, LTA…) u/s 10"],
    ["professional_tax", "Professional tax u/s 16(iii)"],
    ["other_income", "Other income (interest etc.)"],
    ["home_loan_interest", "Home loan interest u/s 24(b)"],
  ]],
  ["Deductions", [
    ["deduction_80c", "80C (PF, ELSS, PPF, LIC…)"],
    ["deduction_80ccd_1b", "80CCD(1B) - own NPS"],
    ["deduction_80ccd_2", "80CCD(2) - employer NPS"],
    ["deduction_80d", "80D - health insurance"],
    ["deduction_80tta", "80TTA - savings interest"],
    ["other_deductions", "Other Chapter VI-A"],
  ]],
  ["Tax paid", [["tds", "TDS deducted by employer"]]],
];
const EMPTY = Object.fromEntries(FIELDS.flatMap(([, f]) => f.map(([k, , t]) => [k, t === "text" ? "" : 0])));

function download(name, obj) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}

function RegimeCard({ r, best }) {
  return (
    <div className={"card regime" + (best ? " best" : "")}>
      <div className="card-head">
        <h3>{r.regime === "new" ? "New regime" : "Old regime"}</h3>
        {best && <Badge tone="ok">Recommended</Badge>}
      </div>
      <div className="regime-total">{inr(r.total_tax)}</div>
      <table className="kv">
        <tbody>
          <tr><td>Gross salary</td><td>{inr(r.gross_salary)}</td></tr>
          {r.exempt_allowances > 0 && <tr><td>− Exempt allowances</td><td>{inr(r.exempt_allowances)}</td></tr>}
          <tr><td>− Standard deduction</td><td>{inr(r.standard_deduction)}</td></tr>
          {r.professional_tax > 0 && <tr><td>− Professional tax</td><td>{inr(r.professional_tax)}</td></tr>}
          {r.house_property !== 0 && <tr><td>House property</td><td>{inr(r.house_property)}</td></tr>}
          {r.other_income > 0 && <tr><td>+ Other income</td><td>{inr(r.other_income)}</td></tr>}
          {Object.entries(r.deductions).map(([k, v]) => <tr key={k}><td>− {k}</td><td>{inr(v)}</td></tr>)}
          <tr className="strong"><td>Taxable income</td><td>{inr(r.taxable_income)}</td></tr>
          <tr><td>Tax on income</td><td>{inr(r.tax_on_income)}</td></tr>
          {r.rebate_87a > 0 && <tr><td>− Rebate 87A</td><td>{inr(r.rebate_87a)}</td></tr>}
          {r.surcharge > 0 && <tr><td>+ Surcharge</td><td>{inr(r.surcharge)}</td></tr>}
          <tr><td>+ Health & education cess 4%</td><td>{inr(r.cess)}</td></tr>
          <tr className="strong"><td>Total tax</td><td>{inr(r.total_tax)}</td></tr>
          <tr><td>TDS already paid</td><td>{inr(r.tds)}</td></tr>
          <tr className={"strong " + (r.refund_or_payable >= 0 ? "pos" : "neg")}>
            <td>{r.refund_or_payable >= 0 ? "Refund due" : "Tax payable"}</td><td>{inr(Math.abs(r.refund_or_payable))}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

export default function Tax() {
  const [data, setData] = useState(EMPTY);
  const [upload, setUpload] = useState(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const onFile = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const r = await api.uploadForm16(file);
      setUpload(r);
      setData({ ...EMPTY, ...Object.fromEntries(Object.entries(r.fields).map(([k, v]) => [k, v ?? EMPTY[k]])) });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const payload = () => Object.fromEntries(Object.entries(data).map(([k, v]) => [k, typeof EMPTY[k] === "number" ? Number(v) || 0 : v || null]));

  const compute = async () => {
    setError("");
    try {
      setResult(await api.computeTax(payload()));
    } catch (err) {
      setError(err.message);
    }
  };

  const draft = async (regime) => {
    try {
      const d = await api.itrDraft(payload(), regime);
      download(`ITR1_draft_AY${d.assessment_year}_${regime}.json`, d);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <>
      <PageHeader title="Tax & ITR" subtitle="Upload your Form 16, check what was read, compare regimes and download a draft ITR-1. FY 2025-26 (AY 2026-27)." />

      <div className="card upload">
        <label className="dropzone">
          <input type="file" accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.webp" onChange={onFile} hidden />
          <span className="drop-icon">⇪</span>
          <span><b>{busy ? "Reading your Form 16…" : "Upload Form 16"}</b> (PDF or a photo/scan)</span>
          <span className="muted small">Digital PDFs are read directly; scans and photos go through OCR.</span>
        </label>
        {upload && (
          <div className="upload-result">
            <Badge tone={upload.method === "ocr" ? "ai" : "ok"}>{upload.method === "ocr" ? "Read with OCR" : "Read from PDF text"}</Badge>{" "}
            Read {upload.found.length} fields (highlighted in green).
            {upload.missing.length > 0 && <> Couldn't find: <b>{upload.missing.join(", ").replace(/_/g, " ")}</b>. Fill them in below.</>}
          </div>
        )}
      </div>

      {error && <div className="alert error">{error}</div>}

      <div className="card">
        <div className="card-head">
          <h3>Review your details</h3>
          <span className="muted small">Annual amounts in ₹. Edit anything that was read wrong, or enter it all by hand.</span>
        </div>
        {FIELDS.map(([group, fields]) => (
          <fieldset key={group}>
            <legend>{group}</legend>
            <div className="form-grid">
              {fields.map(([k, lbl, type]) => (
                <label key={k} className={upload && upload.found.includes(k) ? "found" : ""}>
                  {lbl}
                  <input type={type || "number"} min={type ? undefined : 0} step="any" value={data[k] ?? ""}
                         onChange={(e) => setData({ ...data, [k]: e.target.value })} />
                </label>
              ))}
            </div>
          </fieldset>
        ))}
        <div className="form-actions">
          <button className="btn primary" onClick={compute} disabled={!Number(data.gross_salary)}>Compare old vs new regime</button>
        </div>
      </div>

      {result && (
        <>
          <div className="alert ok big">
            The <b>{result.recommended_regime} regime</b> saves you <b>{inr(result.savings)}</b> this year.
          </div>
          <div className="grid two">
            <RegimeCard r={result.new} best={result.recommended_regime === "new"} />
            <RegimeCard r={result.old} best={result.recommended_regime === "old"} />
          </div>
          {result.tips.length > 0 && (
            <div className="card">
              <h3>Ways to save</h3>
              <ul className="insight-list">{result.tips.map((t, i) => <li key={i}>{t}</li>)}</ul>
            </div>
          )}
          <div className="card">
            <h3>Draft ITR-1 (Sahaj)</h3>
            <p className="muted">
              A JSON draft laid out like the ITR-1 form. Use it to fill and check your return on the income tax
              e-filing portal. It is not the official upload file, so review every figure before you file.
            </p>
            <div className="row">
              <button className="btn primary" onClick={() => draft(result.recommended_regime)}>
                Download draft ({result.recommended_regime} regime)
              </button>
              <button className="btn ghost" onClick={() => draft(result.recommended_regime === "new" ? "old" : "new")}>
                Download {result.recommended_regime === "new" ? "old" : "new"} regime draft
              </button>
            </div>
          </div>
        </>
      )}
      <p className="muted small">Estimates for salaried individuals under the Income-tax Act 1961 rules for FY 2025-26. Capital gains and business income are not covered. This is not tax advice.</p>
    </>
  );
}
