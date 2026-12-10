import {useEffect,useState} from 'react'
import {Link,useParams} from 'react-router-dom'
import {Card} from '../components/ui/card'
import {display,useResource,type RecordData} from '../data'

export function Library(){
 const {data,error}=useResource('evidence')
 const [q,setQ]=useState('')
 const term=q.trim().toLowerCase()
 const refs=(data?.references||[]).filter((r:RecordData)=>!term||[r.title,r.authors,r.key_finding,r.study_design,r.phase].some(v=>String(v||'').toLowerCase().includes(term)))
 return <Card>
  <h2>Publications &amp; Evidence Library</h2>
  <p>Published literature references indexed for educational context. Study metrics belong to published cohorts and are not clinical performance claims for this software prototype.</p>
  <label className="field">Search Publications &amp; Biomarkers<input value={q} onChange={e=>setQ(e.target.value)} placeholder="Filter by author, biomarker, ICG, ERAS, DULK…"/></label>
  {refs.map((r:RecordData)=><article className="citation" key={r.reference_id}><small>{r.study_design} · {r.year} · {display(r.verification_status)}</small><h3>{r.title}</h3><p>{r.key_finding}</p><div className="actions"><Link to={'/research/'+r.reference_id}>Open Evidence Record</Link><a href={r.url} target="_blank" rel="noreferrer">View Publication</a></div></article>)}
  {!data&&<p>{error||'Loading sources…'}</p>}
  {data&&!refs.length&&<p>No matching evidence records found.</p>}
 </Card>
}

export function Article(){
 const {articleId=''}=useParams()
 const {data,error}=useResource('evidence')
 if(!data)return <Card><p role="status">{error||'Loading evidence…'}</p></Card>
 const article=data.references.find((r:RecordData)=>r.reference_id===articleId)
 if(!article)return <Card><h2>Evidence Record Unavailable</h2><p>No publication with identifier {articleId} exists in the project library.</p><Link to="/research">Return to Research Library</Link></Card>
 const claims=(data.claims_audit||[]).filter((c:RecordData)=>c.reference_id===articleId)
 return <Card><Link to="/research">← Research Library</Link><small>{article.journal} · {article.year}</small><h2>{article.title}</h2><p>{article.authors}</p><div className="row"><span>Study Design</span><b>{article.study_design}</b></div><div className="row"><span>Study Population</span><b>{article.population}</b></div><div className="row"><span>Verification Status</span><b>{display(article.verification_status)}</b></div><h3>Reported Key Finding</h3><p>{article.key_finding}</p><h3>Study Limitations</h3><p>{article.limitation}</p><a href={article.url} target="_blank" rel="noreferrer">View Publication</a>{claims.map((c:RecordData)=><div className="inset" key={c.claim_id}><h3>{c.claim_id}</h3><p>{c.text}</p><p>{c.published_vs_prototype}</p><small>{c.limitations}</small></div>)}</Card>
}

export function Settings(){
 return <div className="grid3">
  <Card><h2>Software Demonstration</h2><p>AnastoSense runs as a software-only research prototype. Surveillance inputs are manually entered or simulated; no physical bedside hardware is connected.</p><div className="row"><span>Data Source</span><b>Synthetic Demonstration Only</b></div><div className="row"><span>Clinical Use</span><b>Not For Clinical Use</b></div><Link to="/simulator">Open Scenario Simulator →</Link></Card>
  <Card><h2>Workspace Preferences</h2><p>The selected fictional case persists across routes in this browser so Prediction, Prevention, and Diagnosis remain synchronised.</p><div className="actions"><Link to="/settings/developer">Developer Tools</Link><Link to="/about">About AnastoSense</Link><a href="/legacy">Original Interface</a></div></Card>
  <Card><h2>Clinical Governance</h2><p>Research prototype · Not for clinical use. The adapted checklist, synthetic machine learning models, and Modified DULK reference do not diagnose anastomotic leakage or guide clinical treatment.</p></Card>
 </div>
}

export function Developer(){
 const [health,setHealth]=useState<RecordData|null>(null),[config,setConfig]=useState<RecordData|null>(null),[error,setError]=useState('')
 const savedBaseline=(()=>{try{return localStorage.getItem('ANASTOSENSE_BASELINE_STATE')}catch{return null}})()
 useEffect(()=>{let active=true;Promise.all([fetch('/health').then(r=>r.json()),fetch('/api/v1/config').then(r=>r.json())]).then(([h,c])=>{if(active){setHealth(h);setConfig(c)}}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[])
 return <div className="split">
  <Card><Link to="/settings">← Settings</Link><h2>Local Services &amp; API Diagnostics</h2><p>Same-origin FastAPI backend using stored synthetic machine learning evaluation artefacts without retraining.</p>{error&&<p role="alert">{error}</p>}<div className="row"><span>Backend Health</span><b>{display(health?.status)}</b></div><div className="row"><span>Application Version</span><b>{display(config?.version||health?.version)}</b></div><div className="row"><span>Model Analytics Endpoint</span><b><Link to="/models">Model Analytics API</Link></b></div><p>{config?.disclaimer}</p></Card>
  <Card><h2>Exported Baseline Snapshot</h2><p>Developer inspection view of the immutable risk baseline saved in browser storage.</p><pre className="jsonbox">{savedBaseline?JSON.stringify(JSON.parse(savedBaseline),null,2):'No baseline locked in browser storage yet.'}</pre></Card>
 </div>
}

export function About(){
 return <Card><h2>About AnastoSense</h2><p>Team EUREKA educational and research prototype for colorectal anastomotic leakage risk stratification, prevention evidence synthesis, and postoperative surveillance. All cases, simulated trends, and machine learning evaluations use fictional or synthetic data.</p><div className="row"><span>Primary Workflow</span><b>Prediction → Prevention → Diagnosis</b></div><div className="row"><span>Prediction Scope</span><b>Preoperative Prediction → Intraoperative Prediction → Risk Summary &amp; Baseline</b></div><div className="row"><span>Postoperative Scoring Reference</span><b>Modified DULK (Provisional Reference inside Diagnosis Overview)</b></div><div className="row"><span>Physical Hardware Demonstration</span><b>Out of Scope (Optional Future Research)</b></div><p>Drain Fluid Amylase (DFA) remains an investigational biomarker. Current software does not physically measure amylase activity and never converts optical counts into enzyme concentration (U/L).</p><Link to="/research">Open Research Library →</Link></Card>
}

export function NotFound(){
 return <Card><h2>Page Unavailable</h2><p>That route is not part of the AnastoSense workspace.</p><div className="actions"><Link to="/">Overview</Link><Link to="/cases">Cases</Link><Link to="/prediction">Prediction</Link><Link to="/diagnosis">Diagnosis</Link><Link to="/models">Model Analytics</Link></div></Card>
}
