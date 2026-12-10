import {useState} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter,Link,NavLink,Routes,Route,Navigate,useLocation} from 'react-router-dom'
import {Activity,BookOpen,ChartNoAxesCombined,ChevronRight,ClipboardList,Database,FlaskConical,HeartPulse,House,Menu,Microscope,PanelLeftClose,Radio,Stethoscope,Users,X} from 'lucide-react'
import {Card} from './components/ui/card'
import {Button} from './components/ui/button'
import {Prediction} from './Prediction'
import {Prevention} from './Prevention'
import {Gauge,Spark,Trend} from './Charts'
import {display,time,useResource,type RecordData} from './data'
import {CaseDirectory,NewCase,CaseRecord} from './pages/Cases'
import {SymptomsPage,GeneralExaminationPage,Laboratory,ImagingPage} from './pages/DiagnosisExtra'
import {Models} from './pages/Models'
import {Library as ResearchLibrary,Article,Settings,Developer,About,NotFound} from './pages/ResearchPages'
import {SimulatorPage} from './pages/SimulatorPage'
import './style.css'

const workflow=[
 {path:'/prediction',name:'Prediction',detail:'Preoperative & Intraoperative Risk',icon:ClipboardList},
 {path:'/prevention',name:'Prevention',detail:'Evidence & Innovation Hub',icon:BookOpen},
 {path:'/diagnosis',name:'Diagnosis',detail:'Postoperative Surveillance',icon:HeartPulse}
]

const navigation=[
 {path:'/',name:'Overview',icon:House},
 {path:'/cases',name:'Cases',icon:Users},
 ...workflow,
 {path:'/simulator',name:'Scenario Simulator',icon:Radio},
 {path:'/models',name:'Model Analytics',icon:ChartNoAxesCombined},
 {path:'/research',name:'Research Library',icon:Microscope},
 {path:'/settings',name:'Settings',icon:Database},
 {path:'/about',name:'About',icon:BookOpen}
]

const diagnosisTabs:[string,string][]=[
 ['','Overview'],
 ['symptoms','Symptoms'],
 ['examination','General Examination'],
 ['laboratory','Laboratory'],
 ['imaging','Imaging'],
 ['fluid','Fluid Assessment']
]

function Timeline({id,revision}:{id:string,revision:number}){
 const {data,error}=useResource('timeline/'+id,revision)
 return <Card>
  <h2>Longitudinal Case Timeline</h2>
  {data?.timeline.slice(0,10).map((e:RecordData)=><div className="event" key={e.id}><span className="eventdot"/><div><b>{display(e.kind)}</b><p>{e.detail}</p></div><small>{time(e.timestamp)}</small></div>)}
  {!data?.timeline.length&&<p>{error||(!data?'Loading longitudinal timeline…':'No events recorded for this case.')}</p>}
 </Card>
}

function Measurements({trends}:{trends:RecordData}){
 return <div>{Object.entries(trends).map(([k,v])=><div className="row" key={k}><span>{display(v.metric||k)}<small>{v.latest_timestamp?time(v.latest_timestamp)+' · Simulated · '+display(v.freshness):'No sample recorded'}</small></span><b>{v.current??'Unavailable'} <small>{v.unit}</small></b></div>)}</div>
}

function FluidAssessmentCard({data,historyRows}:{data:RecordData,historyRows:RecordData[]}){
 const amylase=data.primary_amylase,local=data.secondary_local
 return <Card>
  <h2>Fluid Assessment</h2>
  <p>Primary Investigational Biomarker: <strong>Drain Fluid Amylase (DFA)</strong>. Never physically measured by current software and never converted from optical signals.</p>
  <div className="row"><span>Drain Pathway Status</span><b>{display(data.drain_bifurcation.drain_present)}</b></div>
  <div className="row"><span>Drain Fluid Amylase (DFA)</span><b>{amylase.activity_u_l==null?'Unavailable':amylase.activity_u_l+' U/L'}</b></div>
  <p className="note">{amylase.display_message}</p>
  {local.applicable?<>
   <h3>Simulated Local Drain Trends</h3>
   <Measurements trends={local.trends}/>
   <div className="sparkgrid">
    <Spark rows={historyRows} field="optical_intensity_raw" label="Optical Intensity (Raw)" unit="counts"/>
    <Spark rows={historyRows} field="turbidity_relative" label="Relative Turbidity" unit="relative"/>
    <Spark rows={historyRows} field="drain_volume_ml" label="Drain Output Volume" unit="mL"/>
   </div>
  </>:<p className="note">{local.message}</p>}
  <div className="actions"><Link to="/simulator">Open Scenario Simulator →</Link></div>
 </Card>
}

function ModifiedDulkCard({dulk}:{dulk:RecordData}){
 const domains=dulk?.domain_states||{}
 const labels=dulk?.domain_labels||{}
 return <Card>
  <div className="cardtop"><h2>Modified DULK Score (Provisional Reference)</h2><Link to="/diagnosis/symptoms">Update Parameters ↗</Link></div>
  <p>Literature-adapted 4-parameter postoperative screening score (maximum 4 points; 1 point per positive parameter). Unassessed parameters are never converted to 0 points.</p>
  <div className="metrics mini">
   <div><small>Score (Assessed)</small><strong>{dulk?`${dulk.positive_count} / 4`:'—'}</strong><small>{dulk?`${dulk.assessed_count} / 4 assessed`:'Unavailable'}</small></div>
   <div><small>Screening Flag (≥ 1)</small><strong>{dulk?.screening_positive?'Positive':'Inactive'}</strong><small>{display(dulk?.status)}</small></div>
   <div><small>Latest CRP (&gt; 250 mg/L)</small><strong>{dulk?.latest_crp_mg_l??'—'}</strong><small>{dulk?.latest_crp_mg_l!=null?(dulk.crp_gt_250_triggered?'Exceeds 250 mg/L':'≤ 250 mg/L'):'No CRP recorded'}</small></div>
   <div><small>Respiratory Rate (≥ 20)</small><strong>{dulk?.latest_rr_bpm??'—'}</strong><small>{dulk?.latest_rr_bpm!=null?(dulk.rr_ge_20_triggered?'≥ 20 breaths/min':'< 20 breaths/min'):'No sample'}</small></div>
  </div>
  {['clinical_condition','abdominal_pain_away_from_wound','crp','respiratory_rate'].map(k=><div className="row" key={k}><span>{labels[k]||display(k)}</span><b>{display(domains[k]||'unknown')}</b></div>)}
  <p className="note">{dulk?.governance_note}</p>
 </Card>
}

function Monitor({record,revision,overview=false}:{record:RecordData,revision:number,overview?:boolean}){
 const id=record.patient.case_id
 const {data,error}=useResource('surveillance/'+id,revision),history=useResource('sensors/history/'+id,revision)
 const rawSection=useLocation().pathname.split('/')[2]||''
 const section={clinical:'symptoms',systemic:'examination',local:'fluid'}[rawSection]||rawSection
 if(!data)return <p role="status">{error||'Loading case surveillance…'}</p>
 const historyRows=history.data?.readings||[]

 if(section==='timeline')return <Timeline id={id} revision={revision}/>
 if(section==='fluid')return <FluidAssessmentCard data={data} historyRows={historyRows}/>

 const risk=record.risk_assessment,score=risk?.raw_score??null,state=data.integrated_research_summary,hr=data.secondary_systemic.trends.heart_rate_bpm
 const bp=data.secondary_systemic.blood_pressure

 return <>
  {overview&&<div className="workflow">{workflow.map(({path,name,detail,icon:Icon})=><Link key={path} to={path}><span className="iconbox"><Icon size={21}/></span><span><b>{name}</b><small>{detail}</small></span><ChevronRight size={16}/></Link>)}</div>}
  <div className="metrics">
   {[
    [ClipboardList,'Checklist Completion',Object.values(risk?.items||{}).filter(v=>v!=='unknown').length+' / 7','Documented Factors'],
    [Database,'Risk Baseline',data.locked_baseline?'Locked':'Pending',data.locked_baseline?.baseline_id||'No Saved Baseline'],
    [Radio,'Simulation Status',display(state?.state_level||'ready'),'Software Simulator · Synthetic'],
    [FlaskConical,'Drain Fluid Amylase (DFA)',data.primary_amylase.activity_u_l==null?'Unavailable':data.primary_amylase.activity_u_l+' U/L','Investigational Marker']
   ].map(([icon,title,value,sub])=>{
    const Icon=icon as typeof Activity
    return <Card key={String(title)}><span className="metriclabel"><Icon size={17}/>{String(title)}</span><strong>{String(value)}</strong><small>{String(sub)}</small></Card>
   })}
  </div>

  <div className="split">
   <Card><div className="cardtop"><h2>General Examination Summary</h2><Link to="/diagnosis/examination">View Details ↗</Link></div><div className="heroValue">{hr.current??'Unavailable'} <small>beats/min</small></div><small>Heart Rate · Blood Pressure (BP): {bp?.formatted||'Unavailable'} · {display(hr.freshness)}</small>{history.error?<p>{history.error}</p>:<Trend rows={historyRows}/>}</Card>
   <Card><div className="cardtop"><h2>Perioperative Risk Assessment</h2><Link to="/prediction/summary">Summary ↗</Link></div><Gauge score={score}/><div className="row"><span>Prototype Category</span><b>{display(risk?.effective_tier)}</b></div><small>Adapted 7-item checklist · Clinical validation pending</small></Card>
  </div>

  {!overview&&<ModifiedDulkCard dulk={data.modified_dulk}/>}

  <div className="split">
   <Timeline id={id} revision={revision}/>
   <Card>
    <div className="cardtop"><h2>Fluid Assessment Summary</h2><Link to="/diagnosis/fluid">Open Fluid Assessment ↗</Link></div>
    <p>{data.primary_amylase.display_message}</p>
    <div className="row"><span>Drain Pathway</span><b>{display(data.drain_bifurcation.drain_present)}</b></div>
    <div className="row"><span>Research Scenario State</span><b>{display(state?.state_level)}</b></div>
    <div className="actions"><Link to="/diagnosis/symptoms">Symptoms →</Link><Link to="/diagnosis/examination">General Examination →</Link><Link to="/diagnosis/laboratory">Laboratory →</Link><Link to="/diagnosis/imaging">Imaging →</Link><Link to="/diagnosis/fluid">Fluid Assessment →</Link></div>
   </Card>
  </div>
 </>
}

function DiagnosisTabs(){
 const sub=useLocation().pathname.split('/')[2]||''
 const normalized={clinical:'symptoms',systemic:'examination',local:'fluid',timeline:''}[sub]??sub
 return <div className="tabs">{diagnosisTabs.map(([s,label])=><Link className={normalized===s?'selected':''} key={label} to={'/diagnosis'+(s?'/'+s:'')}>{label}</Link>)}</div>
}

function Shell(){
 const {pathname}=useLocation(),[revision,rev]=useState(0),changed=()=>rev(v=>v+1)
 const {data,error}=useResource('demo/cases',revision)
 const [id,select]=useState(()=>{try{return localStorage.getItem('anasto.ui1.case')||'CASE-A'}catch{return 'CASE-A'}})
 const [drawer,show]=useState(false),[collapsed,collapse]=useState(false)
 const cases:RecordData[]=data?.cases||[],record=cases.find(r=>r.patient.case_id===id)||cases[0]
 function choose(v:string){select(v);try{localStorage.setItem('anasto.ui1.case',v)}catch{}}
 const current=navigation.find(n=>n.path==='/'?pathname==='/':pathname.startsWith(n.path))
 const subCrumb=(()=>{
  if(pathname.startsWith('/diagnosis/symptoms')||pathname.startsWith('/diagnosis/clinical'))return 'Symptoms'
  if(pathname.startsWith('/diagnosis/examination')||pathname.startsWith('/diagnosis/systemic'))return 'General Examination'
  if(pathname.startsWith('/diagnosis/laboratory'))return 'Laboratory'
  if(pathname.startsWith('/diagnosis/imaging'))return 'Imaging'
  if(pathname.startsWith('/diagnosis/fluid')||pathname.startsWith('/diagnosis/local'))return 'Fluid Assessment'
  return ''
 })()
 const title=pathname==='/'?'Clinical Overview':current?.name==='Diagnosis'?(subCrumb?'Diagnosis · '+subCrumb:'Postoperative Surveillance'):current?.name||'Page Unavailable'
 const links=navigation.map(({path,name,icon:Icon})=><NavLink key={path} end={path==='/'} to={path} onClick={()=>show(false)}><Icon size={18}/><span>{name}</span></NavLink>)

 return <div className={'app '+(collapsed?'compact ':'')+(drawer?'opened':'')}>
  <aside>
   <div className="brand"><span className="brandmark"><Activity/></span><span>AnastoSense<small>Team EUREKA</small></span></div>
   <div className="navcaption">Workspace</div>
   <nav aria-label="Primary navigation">{links}</nav>
   <div className="railfoot"><a href="/legacy"><PanelLeftClose size={16}/> <span>Original Interface</span></a><button className="collapse" onClick={()=>collapse(!collapsed)} aria-label="Toggle sidebar"><Menu size={16}/></button></div>
  </aside>
  {drawer&&<button className="scrim" onClick={()=>show(false)} aria-label="Close menu"/>}
  <div className="workspace">
   <header>
    <button className="mobiletoggle" onClick={()=>show(!drawer)} aria-label="Navigation menu">{drawer?<X/>:<Menu/>}</button>
    <div className="crumb">Workspace <ChevronRight size={13}/> <b>{current?.name||title}</b>{subCrumb&&<><ChevronRight size={13}/> <b>{subCrumb}</b></>}</div>
    <div className="tools"><span className="mode">Software Demo · Synthetic</span><select aria-label="Selected fictional case" value={record?.patient.case_id||''} onChange={e=>choose(e.target.value)}>{cases.map(c=><option key={c.patient.case_id} value={c.patient.case_id}>{c.patient.case_id} · {c.patient.fictional_name}</option>)}</select></div>
   </header>
   <main>
    <div className="pagehead"><div><div className="eyebrow">Perioperative Surveillance</div><h1>{title}</h1></div></div>
    {record&&<div className="context"><span className="avatar">{record.patient.fictional_name.split(' ').map((w:string)=>w[0]).slice(0,2).join('')}</span><div><b>{record.patient.fictional_name}</b><small>Fictional Case {record.patient.case_id} · {record.patient.age??'Age Unknown'} Years</small></div><div className="casefact"><small>Procedure</small>{record.surgery?.exact_site||'Not Specified'}</div><div className="casefact"><small>Approach</small>{display(record.surgery?.approach)}</div><div className="casefact"><small>Surgical Drain</small>{display(record.surgery?.drain_present)}</div></div>}
    {record?<Routes>
     <Route path="/" element={<Monitor record={record} revision={revision} overview/>}/>
     <Route path="/prediction/postoperative" element={<Navigate to="/prediction/summary" replace/>}/>
     <Route path="/prediction/*" element={<Prediction key={record.patient.case_id} record={record} changed={changed}/>}/>
     <Route path="/prevention/*" element={<Prevention/>}/>
     <Route path="/diagnosis/*" element={<><DiagnosisTabs/><Routes>
      <Route path="symptoms" element={<SymptomsPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="clinical" element={<SymptomsPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="examination" element={<GeneralExaminationPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="systemic" element={<GeneralExaminationPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="laboratory" element={<Laboratory id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="imaging" element={<ImagingPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
      <Route path="fluid" element={<Monitor record={record} revision={revision}/>}/>
      <Route path="local" element={<Monitor record={record} revision={revision}/>}/>
      <Route path="*" element={<Monitor record={record} revision={revision}/>}/>
     </Routes></>}/>
     <Route path="/cases" element={<CaseDirectory cases={cases} choose={choose}/>}/>
     <Route path="/cases/new" element={<NewCase choose={choose} changed={changed}/>}/>
     <Route path="/cases/:caseId" element={<CaseRecord cases={cases} activeId={record.patient.case_id} choose={choose}/>}/>
     <Route path="/simulator" element={<SimulatorPage id={record.patient.case_id} revision={revision} changed={changed}/>}/>
     <Route path="/hardware" element={<Navigate to="/simulator" replace/>}/>
     <Route path="/hardware/*" element={<Navigate to="/simulator" replace/>}/>
     <Route path="/models/*" element={<Models/>}/>
     <Route path="/research" element={<ResearchLibrary/>}/>
     <Route path="/research/:articleId" element={<Article/>}/>
     <Route path="/settings" element={<Settings/>}/>
     <Route path="/settings/developer" element={<Developer/>}/>
     <Route path="/about" element={<About/>}/>
     <Route path="*" element={<NotFound/>}/>
    </Routes>:<Card><p role="status">{error||'Loading fictional cases…'}</p>{error&&<Button onClick={changed}>Retry Connection</Button>}</Card>}
   </main>
   <footer>Research prototype · Not for clinical use.</footer>
  </div>
  <nav className="bottom" aria-label="Mobile navigation">{[[House,'Home','/'],[ChartNoAxesCombined,'Predict','/prediction'],[BookOpen,'Prevent','/prevention'],[Stethoscope,'Monitor','/diagnosis']].map(([i,n,p])=>{const Icon=i as typeof Activity;return <NavLink key={String(n)} end={p==='/'} to={String(p)} onClick={()=>show(false)}><Icon size={18}/>{String(n)}</NavLink>})}<button type="button" aria-label="More navigation" onClick={()=>show(!drawer)}><Menu size={18}/>More</button></nav>
 </div>
}

createRoot(document.getElementById('root')!).render(<BrowserRouter><Shell/></BrowserRouter>)
