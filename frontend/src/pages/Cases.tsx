import {useState,type FormEvent} from 'react'
import {Link,useParams} from 'react-router-dom'
import {Button} from '../components/ui/button'
import {Card} from '../components/ui/card'
import {api,display,useResource,type RecordData} from '../data'

function num(v:string){return v.trim()===''?null:Number(v)}

export function CaseDirectory({cases,choose}:{cases:RecordData[],choose:(id:string)=>void}){
 const [q,setQ]=useState('')
 const term=q.trim().toLowerCase()
 const visible=cases.filter(c=>!term||[c.patient.case_id,c.patient.fictional_name,c.label,c.surgery?.exact_site,c.surgery?.anastomosis_category].some(v=>String(v||'').toLowerCase().includes(term)))
 return <Card>
  <div className="cardtop"><h2>Fictional Case Directory</h2><Link to="/cases/new">+ New Fictional Case</Link></div>
  <p>Synthetic demonstration cases only. No real patient information is recorded.</p>
  <label className="field">Search Fictional Cases<input value={q} onChange={e=>setQ(e.target.value)} placeholder="Filter by case identifier, name, or surgical site…"/></label>
  {visible.map(c=><div className="row" key={c.patient.case_id}><div><b>{c.patient.fictional_name}</b><small>{c.label||c.patient.case_id} · {c.surgery?.exact_site||'Not Specified'} · Surgical Drain: {display(c.surgery?.drain_present)}</small></div><span className="actions"><Link to={'/cases/'+c.patient.case_id} onClick={()=>choose(c.patient.case_id)}>Open Profile</Link><Link to="/prediction/preoperative" onClick={()=>choose(c.patient.case_id)}>Predict</Link></span></div>)}
  {!visible.length&&<p>No matching fictional cases found.</p>}
 </Card>
}

export function NewCase({choose,changed}:{choose:(id:string)=>void,changed:()=>void}){
 const [form,set]=useState({case_id:'CASE-'+Date.now().toString().slice(-6),fictional_name:'',age:'',sex:'unknown',height_cm:'',weight_kg:'',smoking:'unknown',diabetes:'unknown',cardiac_disease:'unknown',anastomosis_category:'unknown',exact_site:'',urgency:'elective',approach:'laparoscopic',drain_present:'present',diverting_stoma:'unknown',operative_duration_min:''})
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[made,setMade]=useState('')
 function put(k:string,v:string){set({...form,[k]:v})}
 async function submit(e:FormEvent){
  e.preventDefault();setBusy(true);setError('')
  try{
   const created=await api('cases',{patient:{case_id:form.case_id.trim(),fictional_name:form.fictional_name.trim(),age:num(form.age),sex:form.sex,height_cm:num(form.height_cm),weight_kg:num(form.weight_kg),smoking:form.smoking,diabetes:form.diabetes,cardiac_disease:form.cardiac_disease,data_source:'synthetic',clinical_use:false},surgery:{anastomosis_category:form.anastomosis_category,exact_site:form.exact_site||null,urgency:form.urgency,approach:form.approach,drain_present:form.drain_present,diverting_stoma:form.diverting_stoma,operative_duration_min:num(form.operative_duration_min)}})
   choose(created.patient.case_id);changed();setMade(created.patient.case_id)
  }catch(err){setError((err as Error).message)}finally{setBusy(false)}
 }
 if(made)return <Card><h2>Fictional Case Saved</h2><p>{made} is now the active demonstration case.</p><div className="actions"><Link to={'/cases/'+made}>Open Case Profile</Link><Link to="/prediction/preoperative">Start Preoperative Prediction</Link></div></Card>
 return <Card>
  <h2>Create Fictional Case</h2>
  <p>Enter synthetic demonstration parameters only. This software does not store real patient health records.</p>
  <form onSubmit={submit} className="formgrid">
   {[['case_id','Case Identifier'],['fictional_name','Fictional Case Name'],['age','Age (Years)'],['height_cm','Height (cm)'],['weight_kg','Weight (kg)'],['exact_site','Anastomotic Site'],['operative_duration_min','Operative Duration (Minutes)']].map(([k,label])=><label className="field" key={k}>{label}<input required={k==='case_id'||k==='fictional_name'} value={form[k as keyof typeof form]} onChange={e=>put(k,e.target.value)}/></label>)}
   <label className="field">Sex<select value={form.sex} onChange={e=>put('sex',e.target.value)}>{['unknown','male','female','other'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   <label className="field">Anastomotic Category<select value={form.anastomosis_category} onChange={e=>put('anastomosis_category',e.target.value)}>{['unknown','colonic','rectal'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   <label className="field">Surgical Urgency<select value={form.urgency} onChange={e=>put('urgency',e.target.value)}>{['elective','emergency','unknown'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   <label className="field">Surgical Approach<select value={form.approach} onChange={e=>put('approach',e.target.value)}>{['laparoscopic','open','robotic','unknown'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   <label className="field">Surgical Drain Status<select value={form.drain_present} onChange={e=>put('drain_present',e.target.value)}>{['present','absent','unknown'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   <label className="field">Diverting Stoma<select value={form.diverting_stoma} onChange={e=>put('diverting_stoma',e.target.value)}>{['unknown','present','absent','na'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>
   {[['smoking','Smoking History'],['diabetes','Diabetes Mellitus'],['cardiac_disease','Cardiac Disease']].map(([k,label])=><label className="field" key={k}>{label}<select value={form[k as keyof typeof form]} onChange={e=>put(k,e.target.value)}>{['unknown','yes','no'].map(x=><option key={x} value={x}>{display(x)}</option>)}</select></label>)}
   <div className="actions"><Button disabled={busy}>{busy?'Saving…':'Save Fictional Case'}</Button><Link to="/cases">Cancel</Link></div>
  </form>
  {error&&<p role="alert">{error}</p>}
 </Card>
}

export function CaseRecord({cases,activeId,choose}:{cases:RecordData[],activeId?:string,choose:(id:string)=>void}){
 const {caseId=''}=useParams()
 const listed=cases.find(c=>c.patient.case_id===caseId)
 const fetched=useResource(listed?'':('cases/'+encodeURIComponent(caseId)))
 const record=listed||fetched.data
 if(!record)return <Card><p role="status">{fetched.error||'Loading case profile…'}</p>{fetched.error&&<Link to="/cases">Back to Cases</Link>}</Card>
 const p=record.patient,s=record.surgery,r=record.risk_assessment
 return <div className="split">
  <Card>
   <div className="cardtop"><h2>{p.fictional_name}</h2><small>Fictional Case Profile</small></div>
   {activeId!==p.case_id&&<p className="notice">This record is not currently selected in the header workspace. <button className="btn outline" onClick={()=>choose(p.case_id)}>Select Case</button></p>}
   <div className="row"><span>Case Identifier</span><b>{p.case_id}</b></div>
   <div className="row"><span>Age / Sex</span><b>{p.age??'Not Assessed'} Years / {display(p.sex)}</b></div>
   <div className="row"><span>Body Mass Index (BMI)</span><b>{p.bmi!=null?p.bmi+' kg/m²':'Not Assessed'}</b></div>
   <div className="row"><span>ASA Physical Status</span><b>{display(p.asa_grade)}</b></div>
   <div className="row"><span>Smoking / Diabetes / Cardiac Disease</span><b>{display(p.smoking)} / {display(p.diabetes)} / {display(p.cardiac_disease)}</b></div>
   <div className="row"><span>Procedure &amp; Anastomotic Site</span><b>{s?.exact_site||'Not Specified'} · {display(s?.anastomosis_category)}</b></div>
   <div className="row"><span>Surgical Approach / Urgency</span><b>{display(s?.approach)} / {display(s?.urgency)}</b></div>
   <div className="row"><span>Surgical Drain / Diverting Stoma</span><b>{display(s?.drain_present)} / {display(s?.diverting_stoma)}</b></div>
   <div className="actions"><Link to="/prediction/preoperative" onClick={()=>choose(p.case_id)}>Prediction</Link><Link to="/diagnosis" onClick={()=>choose(p.case_id)}>Diagnosis</Link><Link to="/simulator" onClick={()=>choose(p.case_id)}>Scenario Simulator</Link></div>
  </Card>
  <Card>
   <h2>Saved Risk Assessment</h2>
   <div className="row"><span>Checklist Raw Score</span><b>{r?.raw_score??'—'} / 7</b></div>
   <div className="row"><span>Effective Risk Tier</span><b>{display(r?.effective_tier)}</b></div>
   <div className="row"><span>Assessment Status</span><b>{display(r?.assessment_status)}</b></div>
   <p>Missing checklist items remain Not Assessed and are never treated as negative findings.</p>
   <Link to="/cases">All Fictional Cases</Link>
  </Card>
 </div>
}
