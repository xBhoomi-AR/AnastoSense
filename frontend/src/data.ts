import {useState,useEffect} from 'react'
export type RecordData=Record<string,any>

const LABELS:Record<string,string>={
 yes:'Yes',
 no:'No',
 unknown:'Not Assessed',
 na:'Not Applicable',
 not_applicable:'Not Applicable',
 present:'Present',
 absent:'Absent',
 indeterminate:'Indeterminate',
 not_reported:'Not Reported',
 not_performed:'Not Performed',
 pending:'Pending',
 report_available:'Report Available',
 available:'Available',
 unavailable:'Unavailable',
 incomplete:'Incomplete',
 complete:'Complete',
 low:'Low',
 moderate:'Moderate',
 high:'High',
 stale:'Stale',
 fresh:'Fresh',
 disconnected:'Disconnected',
 connected:'Connected',
 not_configured:'Not Configured',
 tolerating:'Tolerating Oral Intake',
 poor:'Poor Tolerance',
 intolerant:'Intolerant',
 elective:'Elective',
 emergency:'Emergency',
 laparoscopic:'Laparoscopic',
 open:'Open',
 robotic:'Robotic',
 colonic:'Colonic',
 rectal:'Rectal',
 male:'Male',
 female:'Female',
 other:'Other',
 simulation:'Simulation',
 mock_optical:'Simulated Optical Signal Only',
 simulated_assay:'Simulated Investigational Assay',
 simulated_available:'Simulated Telemetry Available',
 awaiting_readings:'Awaiting Simulated Readings',
 not_applicable_no_drain:'Not Applicable (No Surgical Drain)',
 incomplete_drain_unknown:'Incomplete (Drain Status Not Assessed)',
 heart_rate_bpm:'Heart Rate',
 spo2_percent:'Peripheral Oxygen Saturation (SpO₂)',
 temperature_c:'Body Temperature',
 respiratory_rate_bpm:'Respiratory Rate',
 systolic_bp_mmhg:'Systolic Blood Pressure',
 diastolic_bp_mmhg:'Diastolic Blood Pressure',
 optical_intensity_raw:'Optical Intensity (Raw Counts)',
 turbidity_relative:'Relative Turbidity',
 drain_volume_ml:'Drain Output Volume',
 drain_weight_g:'Drain Effluent Weight',
 pod:'Postoperative Day (POD)',
 crp_mg_l:'C-Reactive Protein (CRP) (mg/L)',
 wbc_10e9_l:'White Blood Cell Count (WBC) (×10⁹/L)',
 neutrophils_10e9_l:'Neutrophils (×10⁹/L)',
 lymphocytes_10e9_l:'Lymphocytes (×10⁹/L)',
 monocytes_10e9_l:'Monocytes (×10⁹/L)',
 platelets_10e9_l:'Platelets (×10⁹/L)',
 pct_ng_ml:'Procalcitonin (PCT) (ng/mL)',
 lactate_mmol_l:'Lactate (mmol/L)',
 creatinine_mg_dl:'Creatinine (mg/dL)',
 albumin_g_dl:'Albumin (g/dL)',
 hb_g_dl:'Haemoglobin (Hb) (g/dL)',
 drain_amylase_u_l:'Drain Fluid Amylase (DFA) (U/L) — Investigational',
 worsening_condition:'Worsening Clinical Condition',
 abdominal_pain_away_from_wound:'Abdominal Pain',
 distension:'Abdominal Distension',
 nausea_vomiting:'Nausea or Vomiting',
 delayed_bowel_function:'Delayed Bowel Function',
 oral_intake_tolerance:'Oral Intake Tolerance',
 clinician_concern:'Clinical Concern',
 visible_gas:'Visible Gas in Surgical Drain',
 perianastomotic_collection:'Perianastomotic Fluid Collection',
 extraluminal_gas:'Extraluminal Gas',
 contrast_extravasation:'Contrast Extravasation',
 free_fluid:'Free Intraperitoneal Fluid',
 clinical_condition:'Clinical Condition (Deterioration vs Previous Day)',
 respiratory_rate:'Respiratory Rate ≥ 20 breaths/min',
 crp:'C-Reactive Protein (CRP) > 250 mg/L',
 smoking:'Smoking History',
 diabetes:'Diabetes Mellitus',
 cardiac_disease:'Cardiac Disease',
 green_stable_demo:'Green — Stable Demonstration Scenario',
 amber_change_detected_demo:'Amber — Change Detected Demonstration Scenario',
 red_high_concern_demo:'Red — High-Concern Demonstration Scenario',
 grey_insufficient:'Grey — Insufficient / Incomplete Information',
 high_concern_demo:'High-Concern Demonstration Flag',
 change_detected_demo:'Change-Detected Demonstration Flag',
 missing_or_incomplete:'Incomplete Documentation Flag',
 baseline_lock:'Risk Baseline Locked',
 laboratory:'Laboratory Result',
 observation:'Symptom & Clinical Entry',
 imaging:'Imaging Report',
 assay:'Investigational Assay Entry',
 surveillance_event:'Surveillance Scenario Event',
 ready:'Ready',
}

export async function api(path:string,body?:unknown){
 const r=await fetch('/api/v1/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
 const data=await r.json()
 if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Request could not be completed ('+r.status+')')
 return data
}

export function useResource(path:string,revision=0){
 const [result,set]=useState<{path:string,data?:RecordData,error?:string}>({path:''})
 useEffect(()=>{if(!path)return;let active=true;api(path).then(data=>{if(active)set({path,data})}).catch(e=>{if(active)set({path,error:e.message})});return()=>{active=false}},[path,revision])
 return !path?{path:''}:result.path===path?result:{path}
}

export function display(v:unknown):string{
 if(v==null||v==='')return 'Unavailable'
 const raw=String(v)
 if(LABELS[raw])return LABELS[raw]
 const cleaned=raw.replaceAll('_',' ').trim()
 if(!cleaned)return 'Unavailable'
 return cleaned.replace(/\b([a-z])/g,m=>m.toUpperCase())
}

export function nowIso(){
 const d=new Date(),p=(n:number)=>String(n).padStart(2,'0'),off=-d.getTimezoneOffset(),sign=off>=0?'+':'-',abs=Math.abs(off)
 return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}${sign}${p(Math.floor(abs/60))}:${p(abs%60)}`
}

export const time=(v?:string)=>v?new Date(v).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}):'Time unavailable'
