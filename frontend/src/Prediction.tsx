import {useEffect,useState} from 'react'
import {Link,useLocation,useNavigate} from 'react-router-dom'
import {api,display,type RecordData} from './data'
import {Gauge} from './Charts'
import {Button} from './components/ui/button'
import {Card} from './components/ui/card'

const fields={
 male_sex:'Male Sex',
 bmi_ge_25:'Body Mass Index (BMI) ≥ 25 kg/m²',
 anastomosis_lt_10cm:'Anastomosis < 10 cm From Anal Verge',
 cardiac_disease:'Cardiac Disease',
 diabetes:'Diabetes Mellitus',
 intraop_complications:'Intraoperative Complications',
 transfusion_gt_2:'Blood Transfusion > 2 Units'
}

const modifiers={
 neoadjuvant_radiotherapy:'Neoadjuvant Radiotherapy',
 operation_gt_3h:'Operation Duration > 3 Hours (Prototype Flag)',
 incomplete_doughnut_or_air_leak:'Incomplete Doughnut or Positive Air-Leak Test'
}

const STAGE_TABS:[string,string][]=[
 ['preoperative','Preoperative Prediction'],
 ['intraoperative','Intraoperative Prediction'],
 ['summary','Final Risk Summary & Baseline']
]

export function Prediction({record,changed}:{record:RecordData,changed:()=>void}){
 const {patient,surgery,risk_assessment:risk}=record,id=patient.case_id,key='anasto.ui1.draft.'+id
 const [draft,setDraft]=useState<RecordData>(()=>{try{const d=JSON.parse(localStorage.getItem(key)||'null');if(d?.items&&d.modifiers)return d}catch{}return {items:risk?.items??{},modifiers:risk?.modifiers??{},override_choice:risk?.override_choice??'auto',override_rationale:risk?.override_rationale??''}})
 const [score,setScore]=useState<RecordData>(),[error,setError]=useState(''),[busy,setBusy]=useState(false),[model,setModel]=useState('')
 const navigate=useNavigate(),rawStage=useLocation().pathname.split('/')[2]||'preoperative'
 const stage=rawStage==='postoperative'?'summary':rawStage

 useEffect(()=>{let active=true;setScore(undefined);setError('');try{localStorage.setItem(key,JSON.stringify(draft))}catch{}
  api('prediction/checklist',{...draft,case_id:id,save_to_db:false}).then(s=>{if(active)setScore(s)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[draft,id,key])
 useEffect(()=>{setModel('')},[stage])

 async function advance(){
  setBusy(true);setError('')
  try{
   if(stage==='summary'){
    if(score?.assessment_status!=='complete'||score.override_blocked_reason)throw Error(score?.override_blocked_reason||'Complete all outstanding checklist parameters before locking the baseline.')
    const b=await api('baselines',{...draft,case_id:id})
    try{localStorage.setItem('ANASTOSENSE_BASELINE_STATE',JSON.stringify(b))}catch{}
    changed()
    navigate('/prevention',{state:{notice:'Risk baseline locked · '+b.baseline_id}})
   }else{
    await api('prediction/checklist',{...draft,case_id:id,save_to_db:true})
    changed()
    navigate('/prediction/'+(stage==='preoperative'?'intraoperative':'summary'))
   }
  }catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }

 async function evaluatePreopModel(){
  setBusy(true);setModel('')
  try{
   const p={...patient,case_id:id,urgency:surgery?.urgency,location:surgery?.anastomosis_category,radiotherapy:patient.radiotherapy}
   const result=await api('prediction/preoperative',p)
   setModel(result.available?'Synthetic Preoperative Model Score: '+result.synthetic_score+' (Experimental research score only; not a clinical risk probability)':result.disclosure)
  }catch(e){setModel((e as Error).message)}finally{setBusy(false)}
 }

 return <>
  <div className="tabs">{STAGE_TABS.map(([s,label])=><Link className={s===stage?'selected':''} key={s} to={'/prediction/'+s}>{label}</Link>)}</div>
  <div className="split">
   <Card>
    <h2>{stage==='summary'?'Final Risk Summary & Baseline Locking':stage==='intraoperative'?'Intraoperative Prediction Factors':'Preoperative Prediction Factors'}</h2>
    {stage==='preoperative'&&<p>Enter information available prior to surgery. Missing parameters remain Not Assessed and are never treated as negative findings.</p>}
    {stage==='intraoperative'&&<p>Record intraoperative checklist parameters and clinical modifiers documented during the procedure.</p>}

    {['preoperative','intraoperative'].includes(stage)&&Object.entries(fields).slice(stage==='preoperative'?0:5,stage==='preoperative'?5:7).map(([k,label])=><label className="row" key={k}><span>{label}</span><select value={draft.items[k]||'unknown'} onChange={e=>setDraft({...draft,items:{...draft.items,[k]:e.target.value}})}><option value="unknown">Not Assessed</option><option value="yes">Yes</option><option value="no">No</option><option value="na">Not Applicable</option></select></label>)}

    {stage==='summary'&&<>
     <h3>Additional Clinical Risk Modifiers (Non-Scored)</h3>
     {Object.entries(modifiers).map(([k,l])=><label className="row" key={k}><span>{l}</span><input type="checkbox" checked={!!draft.modifiers[k]} onChange={e=>setDraft({...draft,modifiers:{...draft.modifiers,[k]:e.target.checked}})}/></label>)}
     <label className="row"><span>Clinician Upgrade Override</span><select value={draft.override_choice} onChange={e=>setDraft({...draft,override_choice:e.target.value})}><option value="auto">Keep Calculated Tier</option><option value="upgrade_moderate">Upgrade to Moderate</option><option value="upgrade_high">Upgrade to High</option></select></label>
     {draft.override_choice!=='auto'&&<label className="field">Describe Override Clinical Rationale<textarea required value={draft.override_rationale||''} onChange={e=>setDraft({...draft,override_rationale:e.target.value})} placeholder="Enter mandatory clinical justification for tier upgrade…"/></label>}
     {score?.clinical_modifier_advisory&&<p className="note">Clinical Modifier Advisory: review documented clinical risk modifiers alongside the baseline checklist.</p>}
    </>}

    {stage==='preoperative'&&<div className="inset">
     <h3>Experimental Preoperative Machine Learning Model</h3>
     <p>Evaluate the synthetic-data Preoperative L2 Logistic Regression demonstration separately from the checklist score. Not validated for clinical use.</p>
     <div className="actions"><Button variant="outline" onClick={evaluatePreopModel} disabled={busy}>Evaluate Preoperative Model</Button><Link to="/models/preoperative">View Model Evaluation →</Link></div>
     {model&&<p role="status">{model}</p>}
    </div>}

    <div className="actions"><Button onClick={advance} disabled={busy||!score}>{stage==='summary'?'Lock Baseline & Continue':'Save & Continue'} →</Button></div>
    {error&&<p role="alert">{error}</p>}
   </Card>

   <Card>
    <div className="eyebrow">Checklist Assessment</div>
    <Gauge score={score?.raw_score??null}/>
    <div className="row"><span>Assessed Items</span><b>{score?.assessed_count??'—'} / 7</b></div>
    <div className="row"><span>Possible Score Range</span><b>{score?score.min_possible_score+'–'+score.max_possible_score:'—'}</b></div>
    <div className="row"><span>Calculated Tier</span><b>{display(score?.calculated_tier)}</b></div>
    <div className="row"><span>Effective Tier</span><b>{display(score?.effective_tier)}</b></div>
    <p className="note">Adapted 7-item perioperative checklist prototype (not Dekker's weighted Colon Leakage Score). Clinical validation is pending.</p>
   </Card>
  </div>
 </>
}
