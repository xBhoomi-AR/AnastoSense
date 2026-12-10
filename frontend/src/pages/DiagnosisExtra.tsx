import {useState,type FormEvent} from 'react'
import {Link} from 'react-router-dom'
import {Spark,Trend} from '../Charts'
import {Button} from '../components/ui/button'
import {Card} from '../components/ui/card'
import {api,display,nowIso,time,useResource,type RecordData} from '../data'

const triOptions:[string,string][]=[['unknown','Not Assessed'],['yes','Yes'],['no','No'],['na','Not Applicable']]
const dulkDomains:[string,string][]=[
 ['clinical_condition','Clinical Condition (Deterioration vs Previous Day)'],
 ['abdominal_pain_away_from_wound','Abdominal Pain (Not Localised to Surgical Wound — DULK Criterion)'],
 ['crp','C-Reactive Protein (CRP) > 250 mg/L'],
 ['respiratory_rate','Respiratory Rate ≥ 20 breaths/min']
]

function num(v:string){return v.trim()===''?null:Number(v)}

function formatBP(sys:unknown,dia:unknown):string{
 const s=typeof sys==='number'&&Number.isFinite(sys)?Math.round(sys):null
 const d=typeof dia==='number'&&Number.isFinite(dia)?Math.round(dia):null
 if(s!=null&&d!=null)return `${s}/${d} mmHg`
 if(s!=null)return `${s}/— mmHg`
 return 'Unavailable'
}

export function SymptomsPage({id,revision,changed}:{id:string,revision:number,changed:()=>void}){
 const {data,error}=useResource('surveillance/'+id,revision)
 const [flags,setFlags]=useState<RecordData>({
  worsening_condition:'unknown',
  abdominal_pain_away_from_wound:'unknown',
  distension:'unknown',
  nausea_vomiting:'unknown',
  delayed_bowel_function:'unknown',
  oral_intake_tolerance:'unknown',
  clinician_concern:'unknown',
  visible_gas:'unknown'
 })
 const [concernDesc,setConcernDesc]=useState('')
 const [dulk,setDulk]=useState<RecordData>(Object.fromEntries(dulkDomains.map(([d])=>[d,'unknown'])))
 const [notes,setNotes]=useState(''),[msg,setMsg]=useState(''),[busy,setBusy]=useState(false)
 const obs=data?.clinical_observations,d=data?.modified_dulk

 async function save(e:FormEvent){
  e.preventDefault();setBusy(true);setMsg('')
  try{
   const saved=await api('observations',{
    case_id:id,
    timestamp:nowIso(),
    pod:null,
    ...flags,
    clinical_concern_description:flags.clinician_concern==='yes'?(concernDesc.trim()||null):null,
    drain_appearance:'not_applicable',
    drain_character:'unknown',
    drain_odour:'unknown',
    modified_dulk_domains:dulk,
    notes:notes.trim()||null,
    source:'fictional_clinical_entry'
   })
   changed();setMsg('Symptom assessment saved · '+saved.observation_id)
  }catch(err){setMsg((err as Error).message)}finally{setBusy(false)}
 }

 const symptomFields:[string,string][]=[
  ['worsening_condition','Worsening Clinical Condition'],
  ['abdominal_pain_away_from_wound','Abdominal Pain'],
  ['distension','Abdominal Distension'],
  ['nausea_vomiting','Nausea or Vomiting'],
  ['delayed_bowel_function','Delayed Bowel Function'],
  ['oral_intake_tolerance','Oral Intake Tolerance'],
  ['visible_gas','Visible Gas in Surgical Drain']
 ]

 return <div className="split">
  <Card>
   <h2>Symptoms Assessment</h2>
   <p>Postoperative symptom record. Unassessed findings remain Not Assessed and are never treated as negative findings.</p>
   {error&&<p role="alert">{error}</p>}
   {obs?<>
    <div className="row"><span>Abdominal Pain</span><b>{display(obs.abdominal_pain_away_from_wound)}</b></div>
    <div className="row"><span>Abdominal Distension</span><b>{display(obs.distension)}</b></div>
    <div className="row"><span>Nausea or Vomiting</span><b>{display(obs.nausea_vomiting)}</b></div>
    <div className="row"><span>Delayed Bowel Function</span><b>{display(obs.delayed_bowel_function)}</b></div>
    <div className="row"><span>Oral Intake Tolerance</span><b>{display(obs.oral_intake_tolerance)}</b></div>
    <div className="row"><span>Clinical Concern</span><b>{display(obs.clinician_concern)}</b></div>
    {obs.clinician_concern==='yes'&&<div className="inset"><h3>Clinical Concern Description</h3><p>{obs.clinical_concern_description||'No description provided.'}</p></div>}
    {obs.notes&&<p className="note">Symptom Notes: {obs.notes}</p>}
   </>:<p>No postoperative symptom assessment has been recorded for this fictional case.</p>}

   <h3>Modified DULK Criterion Context</h3>
   <p>The published Modified DULK criterion for abdominal pain (pain not localised to the surgical wound) is tracked separately inside Diagnosis Overview ({d?d.positive_count+' / 4 positive across '+d.assessed_count+' assessed parameters':'Not Assessed'}).</p>
   <Link to="/diagnosis">View Modified DULK Score in Diagnosis Overview →</Link>
  </Card>

  <Card>
   <h2>Record Symptoms</h2>
   <form onSubmit={save}>
    <div className="formgrid">
     {symptomFields.map(([k,label])=><label className="field" key={k}>
      {label}
      <select value={flags[k]} onChange={e=>setFlags({...flags,[k]:e.target.value})}>
       {(k==='oral_intake_tolerance'
        ?[['unknown','Not Assessed'],['tolerating','Tolerating Oral Intake'],['poor','Poor Tolerance'],['intolerant','Intolerant'],['na','Not Applicable']]
        :triOptions).map(([val,lbl])=><option key={val} value={val}>{lbl}</option>)}
      </select>
     </label>)}
     <label className="field">
      Clinical Concern
      <select value={flags.clinician_concern} onChange={e=>setFlags({...flags,clinician_concern:e.target.value})}>
       {[['unknown','Not Assessed'],['yes','Yes'],['no','No']].map(([val,lbl])=><option key={val} value={val}>{lbl}</option>)}
      </select>
     </label>
    </div>

    {flags.clinician_concern==='yes'&&<label className="field">
     Describe Clinical Concern
     <textarea value={concernDesc} onChange={e=>setConcernDesc(e.target.value)} placeholder="Describe specific bedside clinical concerns…"/>
    </label>}

    <h3>Modified DULK Parameters (Separate Literature Criterion — Max 4 Points)</h3>
    <div className="formgrid">
     {dulkDomains.map(([k,label])=><label className="field" key={k}>
      {label}
      <select value={dulk[k]} onChange={e=>setDulk({...dulk,[k]:e.target.value})}>
       {[['unknown','Not Assessed'],['yes','Yes (1 Point)'],['no','No (0 Points)']].map(([val,lbl])=><option key={val} value={val}>{lbl}</option>)}
      </select>
     </label>)}
    </div>

    <label className="field">
     Additional Symptom Notes
     <textarea value={notes} onChange={e=>setNotes(e.target.value)} placeholder="Optional fictional observation notes…"/>
    </label>
    <div className="actions"><Button disabled={busy}>Save Symptom Assessment</Button></div>
    {msg&&<p role="status">{msg}</p>}
   </form>
  </Card>
 </div>
}

export function GeneralExaminationPage({id,revision,changed}:{id:string,revision:number,changed:()=>void}){
 const {data,error}=useResource('surveillance/'+id,revision)
 const history=useResource('sensors/history/'+id,revision)
 const [form,setForm]=useState({heart_rate_bpm:'',spo2_percent:'',respiratory_rate_bpm:'',temperature_c:'',systolic_bp_mmhg:'',diastolic_bp_mmhg:''})
 const [msg,setMsg]=useState(''),[busy,setBusy]=useState(false)

 const t=data?.secondary_systemic?.trends||{}
 const bp=data?.secondary_systemic?.blood_pressure
 const rows:RecordData[]=history.data?.readings||[]

 async function saveExam(e:FormEvent){
  e.preventDefault();setBusy(true);setMsg('')
  try{
   const ts=nowIso()
   const pid='EXAM-'+id+'-'+Date.now()
   await api('sensors/readings',{
    schema_version:'1.0.0',
    packet_id:pid,
    case_id:id,
    device_id:'MANUAL-EXAM-'+id,
    timestamp:ts,
    source:'manual_examination',
    clinical_use:false,
    systemic:{
     heart_rate_bpm:num(form.heart_rate_bpm),
     spo2_percent:num(form.spo2_percent),
     respiratory_rate_bpm:num(form.respiratory_rate_bpm),
     temperature_c:num(form.temperature_c),
     systolic_bp_mmhg:num(form.systolic_bp_mmhg),
     diastolic_bp_mmhg:num(form.diastolic_bp_mmhg),
     urine_output_ml_hr:null
    },
    quality:{systemic:'manual_entry',local:'unavailable',amylase:'unavailable'}
   })
   changed();setMsg('General examination measurements saved (manual entry).')
  }catch(err){setMsg((err as Error).message)}finally{setBusy(false)}
 }

 return <div className="split">
  <Card>
   <h2>General Examination</h2>
   <p>Manually entered or explicitly simulated physiological examination parameters. Not a physically measured bedside sensor output.</p>
   {error&&<p role="alert">{error}</p>}
   <div className="row"><span>Heart Rate</span><b>{t.heart_rate_bpm?.current??'Unavailable'} <small>beats/min</small></b></div>
   <div className="row"><span>Peripheral Oxygen Saturation (SpO₂)</span><b>{t.spo2_percent?.current??'Unavailable'} <small>%</small></b></div>
   <div className="row"><span>Respiratory Rate</span><b>{t.respiratory_rate_bpm?.current??'Unavailable'} <small>breaths/min</small></b></div>
   <div className="row"><span>Body Temperature</span><b>{t.temperature_c?.current??'Unavailable'} <small>°C</small></b></div>
   <div className="row"><span>Blood Pressure (BP)</span><b>{bp?.formatted||formatBP(t.systolic_bp_mmhg?.current,t.diastolic_bp_mmhg?.current)}</b></div>
   <small>Latest source: {bp?.source?display(bp.source):'Not Assessed'} · {t.heart_rate_bpm?.latest_timestamp?time(t.heart_rate_bpm.latest_timestamp):'No recorded sample'}</small>

   <h3>Heart Rate Trend</h3>
   <Trend rows={rows} field="heart_rate_bpm" seriesName="Heart Rate (beats/min)" unit="beats/min"/>
   <div className="sparkgrid">
    <Spark rows={rows} field="spo2_percent" label="Peripheral Oxygen Saturation (SpO₂)" unit="%"/>
    <Spark rows={rows} field="respiratory_rate_bpm" label="Respiratory Rate" unit="breaths/min"/>
    <Spark rows={rows} field="temperature_c" label="Body Temperature" unit="°C"/>
   </div>
  </Card>

  <Card>
   <h2>Record General Examination</h2>
   <p>Leave any parameter blank if unavailable or unassessed. Blank inputs remain Unavailable and are not assumed normal.</p>
   <form onSubmit={saveExam}>
    <div className="formgrid">
     <label className="field">Heart Rate (beats/min)<input inputMode="decimal" value={form.heart_rate_bpm} onChange={e=>setForm({...form,heart_rate_bpm:e.target.value})} placeholder="e.g. 78"/></label>
     <label className="field">Peripheral Oxygen Saturation (SpO₂) (%)<input inputMode="decimal" value={form.spo2_percent} onChange={e=>setForm({...form,spo2_percent:e.target.value})} placeholder="e.g. 98"/></label>
     <label className="field">Respiratory Rate (breaths/min)<input inputMode="decimal" value={form.respiratory_rate_bpm} onChange={e=>setForm({...form,respiratory_rate_bpm:e.target.value})} placeholder="e.g. 16"/></label>
     <label className="field">Body Temperature (°C)<input inputMode="decimal" value={form.temperature_c} onChange={e=>setForm({...form,temperature_c:e.target.value})} placeholder="e.g. 36.9"/></label>
     <label className="field">Systolic Blood Pressure (mmHg)<input inputMode="decimal" value={form.systolic_bp_mmhg} onChange={e=>setForm({...form,systolic_bp_mmhg:e.target.value})} placeholder="e.g. 120"/></label>
     <label className="field">Diastolic Blood Pressure (mmHg)<input inputMode="decimal" value={form.diastolic_bp_mmhg} onChange={e=>setForm({...form,diastolic_bp_mmhg:e.target.value})} placeholder="e.g. 80"/></label>
    </div>
    <p className="note">Combined Display Preview: <strong>{formatBP(num(form.systolic_bp_mmhg),num(form.diastolic_bp_mmhg))}</strong></p>
    <div className="actions"><Button disabled={busy}>Save Examination Parameters</Button><Link to="/simulator">Open Scenario Simulator →</Link></div>
    {msg&&<p role="status">{msg}</p>}
   </form>
  </Card>
 </div>
}

export function Laboratory({id,revision,changed}:{id:string,revision:number,changed:()=>void}){
 const {data,error}=useResource('surveillance/'+id,revision)
 const [form,set]=useState({pod:'',crp_mg_l:'',wbc_10e9_l:'',neutrophils_10e9_l:'',lymphocytes_10e9_l:'',monocytes_10e9_l:'',platelets_10e9_l:'',pct_ng_ml:'',lactate_mmol_l:'',creatinine_mg_dl:'',albumin_g_dl:'',hb_g_dl:'',drain_amylase_u_l:''})
 const [deranged,setDeranged]=useState('unknown')
 const [derangedDesc,setDerangedDesc]=useState('')
 const [msg,setMsg]=useState(''),[busy,setBusy]=useState(false)
 const labs:RecordData[]=data?.laboratories?.history||[]
 const latestLab=data?.laboratories?.latest
 const derived=data?.laboratories?.derived_indices||{}

 async function save(e:FormEvent){
  e.preventDefault();setBusy(true);setMsg('')
  try{
   const body:RecordData={
    case_id:id,
    timestamp:nowIso(),
    pod:num(form.pod),
    deranged_labs:deranged,
    deranged_labs_description:deranged==='yes'?(derangedDesc.trim()||null):null,
    source:'fictional_manual_lab',
    quality:'simulated',
    cell_count_unit:'10^9/L'
   }
   for(const k of Object.keys(form))if(k!=='pod')body[k]=num(form[k as keyof typeof form])
   const saved=await api('laboratories',body);changed()
   const bits=Object.entries(saved.derived_indices||{}).map(([k,v])=>k+' '+display((v as RecordData).status)+(typeof (v as RecordData).value==='number'?' '+((v as RecordData).value as number):''))
   setMsg('Fictional laboratory entry saved. '+bits.join(' · '))
  }catch(err){setMsg((err as Error).message)}finally{setBusy(false)}
 }

 const labFields:[string,string][]=[
  ['pod','Postoperative Day (POD)'],
  ['crp_mg_l','C-Reactive Protein (CRP) (mg/L)'],
  ['wbc_10e9_l','White Blood Cell Count (WBC) (×10⁹/L)'],
  ['neutrophils_10e9_l','Neutrophils (×10⁹/L)'],
  ['lymphocytes_10e9_l','Lymphocytes (×10⁹/L)'],
  ['monocytes_10e9_l','Monocytes (×10⁹/L)'],
  ['platelets_10e9_l','Platelets (×10⁹/L)'],
  ['pct_ng_ml','Procalcitonin (PCT) (ng/mL)'],
  ['lactate_mmol_l','Lactate (mmol/L)'],
  ['creatinine_mg_dl','Creatinine (mg/dL)'],
  ['albumin_g_dl','Albumin (g/dL)'],
  ['hb_g_dl','Haemoglobin (Hb) (g/dL)'],
  ['drain_amylase_u_l','Drain Fluid Amylase (DFA) (U/L) — Investigational']
 ]

 return <div className="split">
  <Card>
   <h2>Laboratory Investigations</h2>
   <p>Fictional laboratory records for this demonstration. Derived inflammatory ratios are computed only when required cell counts are provided. Drain Fluid Amylase (DFA) is an investigational marker and is never measured or inferred from optical signals.</p>
   {error&&<p role="alert">{error}</p>}
   <div className="metrics mini">
    {[
     ['SIRI','Systemic Inflammation Response Index (SIRI)'],
     ['PLR','Platelet-to-Lymphocyte Ratio (PLR)'],
     ['NLR','Neutrophil-to-Lymphocyte Ratio (NLR)']
    ].map(([k,full])=><div key={k}><small>{full}</small><strong>{derived[k]?.value??'—'}</strong><small>{display(derived[k]?.status)}</small></div>)}
    <div><small>Latest C-Reactive Protein (CRP)</small><strong>{latestLab?.crp_mg_l??'—'}</strong><small>mg/L · Fictional Entry</small></div>
   </div>
   {latestLab&&<div className="inset">
    <div className="row"><span>Deranged Laboratory Findings Reported</span><b>{display(latestLab.deranged_labs)}</b></div>
    {latestLab.deranged_labs==='yes'&&<p>{latestLab.deranged_labs_description||'Description not entered (do not interpret absence of text as normal).'}</p>}
   </div>}
   <div className="tablewrap">
    <table>
     <thead><tr><th>Timestamp</th><th>CRP (mg/L)</th><th>WBC (×10⁹/L)</th><th>Hb (g/dL)</th><th>NLR</th><th>DFA (U/L)</th><th>Deranged</th></tr></thead>
     <tbody>
      {labs.map(l=><tr key={l.lab_id}><td>{time(l.timestamp)}</td><td>{l.crp_mg_l??'—'}</td><td>{l.wbc_10e9_l??'—'}</td><td>{l.hb_g_dl??'—'}</td><td>{l.nlr??'—'}</td><td>{l.drain_amylase_u_l??'—'}</td><td>{display(l.deranged_labs)}</td></tr>)}
      {!labs.length&&<tr><td colSpan={7}>No laboratory entries recorded for this case.</td></tr>}
     </tbody>
    </table>
   </div>
  </Card>

  <Card>
   <h2>Add Laboratory Entry</h2>
   <form onSubmit={save}>
    <div className="formgrid">
     {labFields.map(([k,label])=><label className="field" key={k}>{label}<input inputMode="decimal" value={form[k as keyof typeof form]} onChange={e=>set({...form,[k]:e.target.value})}/></label>)}
    </div>
    <label className="field">
     Are there any deranged laboratory findings?
     <select value={deranged} onChange={e=>setDeranged(e.target.value)}>
      <option value="unknown">Not Assessed</option>
      <option value="yes">Yes</option>
      <option value="no">No</option>
     </select>
    </label>
    {deranged==='yes'&&<label className="field">
     Describe Deranged Laboratory Findings
     <textarea value={derangedDesc} onChange={e=>setDerangedDesc(e.target.value)} placeholder="Specify abnormal biomarkers, electrolyte shifts, or haematology trends…"/>
    </label>}
    <p className="note">Absence of a description is never automatically interpreted as normal laboratory findings.</p>
    <div className="actions"><Button disabled={busy}>Save Laboratory Entry</Button></div>
   </form>
   {msg&&<p role="status">{msg}</p>}
  </Card>
 </div>
}

export function ImagingPage({id,revision,changed}:{id:string,revision:number,changed:()=>void}){
 const surv=useResource('surveillance/'+id,revision)
 const timeline=useResource('timeline/'+id,revision)
 const img=surv.data?.imaging
 const events=(timeline.data?.timeline||[]).filter((e:RecordData)=>e.kind==='imaging')
 const [form,set]=useState({
  modality:'Computed Tomography (CT) Abdomen & Pelvis (Fictional)',
  report_status:'not_performed',
  perianastomotic_collection:'not_reported',
  extraluminal_gas:'not_reported',
  contrast_extravasation:'not_reported',
  free_fluid:'not_reported',
  radiologist_impression:''
 })
 const [msg,setMsg]=useState(''),[busy,setBusy]=useState(false)

 async function save(e:FormEvent){
  e.preventDefault();setBusy(true);setMsg('')
  try{
   const saved=await api('imaging',{case_id:id,timestamp:nowIso(),pod:null,...form,radiologist_impression:form.radiologist_impression.trim()||null,source:'fictional_imaging_report'})
   changed();setMsg('Fictional imaging report saved · '+saved.imaging_id+' · '+display(saved.report_status))
  }catch(err){setMsg((err as Error).message)}finally{setBusy(false)}
 }

 return <div className="split">
  <Card>
   <h2>Imaging Findings</h2>
   <p>Structured fictional radiology reporting fields. This software does not analyse medical images or generate radiological diagnoses.</p>
   {surv.error&&<p role="alert">{surv.error}</p>}
   <div className="row"><span>Report Status</span><b>{display(img?.report_status)}</b></div>
   <div className="row"><span>Imaging Modality</span><b>{img?.modality||'Unavailable'}</b></div>
   <div className="row"><span>Perianastomotic Fluid Collection</span><b>{display(img?.perianastomotic_collection)}</b></div>
   <div className="row"><span>Extraluminal Gas</span><b>{display(img?.extraluminal_gas)}</b></div>
   <div className="row"><span>Contrast Extravasation</span><b>{display(img?.contrast_extravasation)}</b></div>
   <div className="row"><span>Free Intraperitoneal Fluid</span><b>{display(img?.free_fluid)}</b></div>
   <p className="note">{img?.radiologist_impression||img?.note||'No radiologist impression recorded.'}</p>
   <h3>Imaging Event History</h3>
   {events.map((e:RecordData)=><div className="row" key={e.id}><span>{time(e.timestamp)}</span><b>{display(e.detail)}</b></div>)}
   {!events.length&&<p>No imaging events recorded on the case timeline.</p>}
  </Card>

  <Card>
   <h2>Add Imaging Report</h2>
   <form onSubmit={save}>
    <div className="formgrid">
     <label className="field">Imaging Modality<input value={form.modality} onChange={e=>set({...form,modality:e.target.value})}/></label>
     <label className="field">
      Report Status
      <select value={form.report_status} onChange={e=>set({...form,report_status:e.target.value})}>
       <option value="not_performed">Not Performed</option>
       <option value="pending">Pending</option>
       <option value="report_available">Report Available</option>
      </select>
     </label>
     {[
      ['perianastomotic_collection','Perianastomotic Fluid Collection'],
      ['extraluminal_gas','Extraluminal Gas'],
      ['contrast_extravasation','Contrast Extravasation'],
      ['free_fluid','Free Intraperitoneal Fluid']
     ].map(([k,lbl])=><label className="field" key={k}>
      {lbl}
      <select value={form[k as keyof typeof form]} onChange={e=>set({...form,[k]:e.target.value})}>
       <option value="not_reported">Not Reported</option>
       <option value="present">Present</option>
       <option value="absent">Absent</option>
       <option value="indeterminate">Indeterminate</option>
      </select>
     </label>)}
    </div>
    <label className="field">Radiologist Impression<textarea value={form.radiologist_impression} onChange={e=>set({...form,radiologist_impression:e.target.value})} placeholder="Enter structured fictional impression…"/></label>
    <div className="actions"><Button disabled={busy}>Save Imaging Report</Button></div>
   </form>
   {msg&&<p role="status">{msg}</p>}
  </Card>
 </div>
}
