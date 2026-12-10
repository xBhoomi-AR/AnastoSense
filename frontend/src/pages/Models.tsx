import {useMemo} from 'react'
import {Link,useLocation} from 'react-router-dom'
import {Bars,Chart,XyLine} from '../Charts'
import {Card} from '../components/ui/card'
import {display,useResource,type RecordData} from '../data'

const plots=['roc_comparison.png','pr_comparison.png','calibration_curves.png','confusion_matrices.png','feature_importance.png','learning_curves.png','threshold_tradeoff.png','model_comparison_table.png']
function num(v:unknown){return typeof v==='number'&&Number.isFinite(v)?v:typeof v==='string'&&v.trim()&&Number.isFinite(Number(v))?Number(v):null}
function shown(v:number|null){return v==null?'—':String(Math.round(v*10000)/10000)}
function pairs(xs?:number[],ys?:number[],sortByX=false){
 if(!xs||!ys)return []
 const pts=xs.map((x,i)=>[Number(x),Number(ys[i])] as [number,number]).filter(p=>Number.isFinite(p[0])&&Number.isFinite(p[1]))
 return sortByX?pts.sort((a,b)=>a[0]-b[0]):pts
}
function confusion(cm:RecordData|undefined){
 const tn=num(cm?.tn),fp=num(cm?.fp),fn=num(cm?.fn),tp=num(cm?.tp)
 if(tn==null||fp==null||fn==null||tp==null)return null
 const sensitivity=tp+fn?tp/(tp+fn):null,specificity=tn+fp?tn/(tn+fp):null,precision=tp+fp?tp/(tp+fp):null
 const f1=precision!=null&&sensitivity!=null&&precision+sensitivity?2*precision*sensitivity/(precision+sensitivity):null
 return {tn,fp,fn,tp,sensitivity,specificity,precision,f1}
}
function Metric({title,value,note}:{title:string,value:string,note?:string}){return <div><small>{title}</small><strong>{value}</strong>{note&&<small>{note}</small>}</div>}

const FEATURE_LABELS:Record<string,string>={
 age:'Patient Age (Years)',
 sex:'Patient Sex',
 bmi:'Body Mass Index (BMI) (kg/m²)',
 smoking:'Smoking History',
 diabetes:'Diabetes Mellitus',
 cardiac_disease:'Cardiac Disease',
 ckd:'Chronic Kidney Disease',
 asa_grade:'ASA Physical Status Grade',
 albumin_g_dl:'Albumin (g/dL)',
 hb_g_dl:'Haemoglobin (Hb) (g/dL)',
 crp_mg_l:'C-Reactive Protein (CRP) (mg/L)',
 urgency:'Surgical Urgency',
 location:'Planned Anastomotic Site',
 radiotherapy:'Neoadjuvant Radiotherapy'
}

export function Models(){
 const section=useLocation().pathname.split('/')[2]||'overview'
 const {data,error}=useResource('models/analytics')
 const view=useMemo(()=>{
  if(!data)return null
  const base=data.preoperative_baseline,exp=data.preoperative_experimental_v2,post=data.postoperative_baseline
  const rows:RecordData[]=data.comparison_table||[]
  const baseRow=rows.find(r=>r.model_key==='logreg_baseline'&&r.calibration_variant==='Uncalibrated')
  const expRow=rows.find(r=>r.model_name===exp?.selected_family&&String(r.calibration_variant).includes('Platt'))||rows.find(r=>num(r.test_auroc)===num(exp?.auroc))
  const baseCm=confusion(base?.confusion_matrix),postCm=confusion(post?.confusion_matrix),expCm=confusion(exp?.confusion_matrix)
  const importance=(data.benchmark?.models?.logreg_baseline?.permutation_importance_train||[]).slice(0,8).map((f:RecordData)=>({
   name:FEATURE_LABELS[String(f.feature)]||display(f.feature),
   value:num(f.importance_mean)||0
  }))
  const sweep=data.benchmark?.models?.logreg_baseline?.threshold_sweep_oof||[]
  const curves=data.benchmark?.learning_curves||{}
  return {base,exp,post,rows,baseRow,expRow,baseCm,postCm,expCm,importance,sweep,curves,audit:data.audit_summary}
 },[data])

 if(!data||!view)return <Card><p role="status">{error||'Loading stored model evaluation…'}</p></Card>
 const tabs:[string,string][]=[['','Overview'],['preoperative','Preoperative Model'],['postoperative','Postoperative (Historical Research)'],['comparison','Model Comparison']]
 return <>
  <div className="tabs">{tabs.map(([s,label])=><Link key={label} className={section===(s||'overview')?'selected':''} to={'/models'+(s?'/'+s:'')}>{label}</Link>)}</div>
  <p className="note">{data.disclosure} Clinical validation is pending. Metrics reflect stored synthetic-data evaluation artefacts only (no retraining or clinical performance claim).</p>
  {section==='overview'&&<Overview view={view}/>}
  {section==='preoperative'&&<Preop view={view}/>}
  {section==='postoperative'&&<Postop view={view}/>}
  {section==='comparison'&&<Comparison view={view}/>}
  {section!=='overview'&&section!=='preoperative'&&section!=='postoperative'&&section!=='comparison'&&<Card><h2>Analytics Section Unavailable</h2><Link to="/models">Return to Model Analytics</Link></Card>}
 </>
}

function Overview({view}:{view:RecordData}){
 const baseA=num(view.base?.auroc),expA=num(view.exp?.auroc)
 const relation=baseA!=null&&expA!=null?(expA>baseA?'The stored experimental test Area Under the Receiver Operating Characteristic Curve (AUROC) is higher than the baseline.':'The stored experimental test AUROC does not exceed the baseline.'):'A direct comparison is unavailable in the stored files.'
 return <div className="split">
  <Card>
   <h2>Synthetic Test Cohort Summary</h2>
   <div className="metrics mini">
    <Metric title="Baseline Preoperative AUROC" value={shown(baseA)} note="L2 Logistic Regression"/>
    <Metric title="Experimental Preoperative AUROC" value={shown(expA)} note={view.exp?.selected_family||'Selected Experiment'}/>
    <Metric title="Historical Postoperative AUROC" value={shown(num(view.post?.auroc))} note="Preserved Research Evaluation Only"/>
    <Metric title="Test Cohort Size" value={String(view.base?.test_samples??'—')} note={(view.base?.positive_events??'—')+' Synthetic Positive Events'}/>
   </div>
   <p>{relation} Model selection used cross-validation inside the training cohort and is not evidence of clinical performance.</p>
   <p>Audit Dataset: {view.audit?.n_rows??'—'} synthetic cases, prevalence {view.audit?.prevalence??'—'}. Target leakage columns found: {(view.audit?.leaked_columns_found||[]).length}.</p>
   <div className="actions"><Link to="/models/preoperative">Preoperative Evaluation →</Link><Link to="/models/postoperative">Historical Postoperative Research →</Link><Link to="/models/comparison">Model Comparison →</Link></div>
  </Card>
  <Card>
   <h2>Stored Comparison Visualisations</h2>
   <div className="plotgrid">{['roc_comparison.png','pr_comparison.png','calibration_curves.png','confusion_matrices.png'].map(name=><img key={name} src={'/plots/'+name} alt={'Stored synthetic evaluation plot: '+name}/>)}</div>
  </Card>
 </div>
}

function Preop({view}:{view:RecordData}){
 const m=view.base,exp=view.exp,cm=view.baseCm,cal=m?.calibration_plot,expCal=exp?.calibration?.curve
 return <div className="split">
  <Card>
   <h2>Preoperative Baseline Model</h2>
   <p>{m?.label}</p>
   <ScoreGrid file={m} derived={cm} row={view.baseRow}/>
   <h3>Confusion Matrix</h3>
   <Matrix cm={cm}/>
   <h3>Receiver Operating Characteristic (ROC) Curve</h3>
   <XyLine label="Stored Preoperative ROC" xName="False Positive Rate" yName="True Positive Rate" diagonal points={pairs(m?.roc_curve?.fpr,m?.roc_curve?.tpr)}/>
   <h3>Precision-Recall Curve</h3>
   <XyLine label="Stored Preoperative Precision-Recall" xName="Recall (Sensitivity)" yName="Precision (PPV)" points={pairs(m?.pr_curve?.recall,m?.pr_curve?.precision,true)}/>
   <h3>Calibration Curve</h3>
   <XyLine label="Stored Preoperative Calibration" xName="Mean Predicted Probability" yName="Observed Positive Proportion" diagonal points={pairs(cal?.mean_predicted_probability,cal?.fraction_of_positives)}/>
  </Card>

  <Card>
   <h2>Experimental Model (Version 2 Benchmark)</h2>
   <p>{exp?.selected_family}. Classification threshold {exp?.threshold}. Calibration method: 5-Fold Sigmoid (Platt) Scaling.</p>
   <ScoreGrid file={exp} derived={view.expCm} row={view.expRow}/>
   {exp?.cv_5fold&&<div className="inset"><h3>5-Fold Cross-Validation (Training Cohort)</h3><div className="row"><span>Cross-Validation AUROC (Mean ± SD)</span><b>{shown(num(exp.cv_5fold.auroc?.mean))} ± {shown(num(exp.cv_5fold.auroc?.std))}</b></div><div className="row"><span>Cross-Validation PR-AUC (Mean ± SD)</span><b>{shown(num(exp.cv_5fold.pr_auc?.mean))} ± {shown(num(exp.cv_5fold.pr_auc?.std))}</b></div><div className="row"><span>Cross-Validation Brier Score (Mean ± SD)</span><b>{shown(num(exp.cv_5fold.brier_score?.mean))} ± {shown(num(exp.cv_5fold.brier_score?.std))}</b></div></div>}
   <h3>Experimental Confusion Matrix</h3>
   <Matrix cm={view.expCm}/>
   <h3>Experimental Calibration Curve</h3>
   <XyLine label="Experimental Calibration Curve" xName="Mean Predicted Probability" yName="Observed Positive Proportion" diagonal points={pairs(expCal?.mean_predicted,expCal?.fraction_positive)}/>
   <h3>Baseline Permutation Feature Importance</h3>
   <p>Relative feature importance stored for the uncalibrated L2 logistic regression training fit.</p>
   <Bars label="Permutation Feature Importance" items={view.importance}/>
   <h3>Threshold Sensitivity-Specificity Trade-Off</h3>
   <Threshold sweep={view.sweep}/>
  </Card>
 </div>
}

function Postop({view}:{view:RecordData}){
 const m=view.post,cal=m?.calibration_plot
 return <Card>
  <h2>Postoperative Model (Historical Research Evaluation)</h2>
  <p>Preserved strictly for historical and synthetic-data research analysis. Postoperative prediction has been removed from the active clinical decision workflow; postoperative monitoring uses Diagnosis instead.</p>
  <ScoreGrid file={m} derived={view.postCm}/>
  <Matrix cm={view.postCm}/>
  <div className="grid3">
   <div><h3>ROC Curve</h3><XyLine label="Historical Postoperative ROC" xName="False Positive Rate" yName="True Positive Rate" diagonal points={pairs(m?.roc_curve?.fpr,m?.roc_curve?.tpr)}/></div>
   <div><h3>Precision-Recall Curve</h3><XyLine label="Historical Postoperative Precision-Recall" xName="Recall (Sensitivity)" yName="Precision (PPV)" points={pairs(m?.pr_curve?.recall,m?.pr_curve?.precision,true)}/></div>
   <div><h3>Calibration Curve</h3><XyLine label="Historical Postoperative Calibration" xName="Mean Predicted Probability" yName="Observed Positive Proportion" diagonal points={pairs(cal?.mean_predicted_probability,cal?.fraction_of_positives)}/></div>
  </div>
 </Card>
}

function Comparison({view}:{view:RecordData}){
 const items=view.rows.filter((r:RecordData)=>r.calibration_variant==='Uncalibrated').map((r:RecordData)=>({name:r.model_name,value:num(r.test_auroc)||0}))
 const series=Object.keys(view.curves).map(name=>({type:'line',name:display(name),showSymbol:true,data:(view.curves[name]||[]).map((p:RecordData)=>[String(p.n_cases),p.test_auroc])}))
 return <div className="split">
  <Card>
   <h2>Untouched Synthetic Test Cohort Comparison</h2>
   <div className="tablewrap">
    <table>
     <thead><tr><th>Model Family</th><th>Calibration</th><th>CV AUROC (Mean ± SD)</th><th>Test AUROC</th><th>Test PR-AUC</th><th>Sensitivity</th><th>Specificity</th><th>F1 Score</th><th>Brier Score</th></tr></thead>
     <tbody>
      {view.rows.map((r:RecordData)=><tr key={r.model_key+r.calibration_variant}>
       <td>{r.model_name}</td><td>{r.calibration_variant}</td>
       <td>{r.cv_auroc_mean} ± {r.cv_auroc_std}</td><td>{r.test_auroc}</td><td>{r.test_pr_auc}</td>
       <td>{r.test_sensitivity}</td><td>{r.test_specificity}</td><td>{r.test_f1}</td><td>{r.test_brier_score}</td>
      </tr>)}
     </tbody>
    </table>
   </div>
   <h3>Uncalibrated Test AUROC Comparison</h3>
   <Bars label="Uncalibrated Test AUROC" items={items}/>
  </Card>
  <Card>
   <h2>Cohort Size Learning Curves &amp; Benchmark Plots</h2>
   <p>Synthetic cohort sizes evaluated in benchmark (1,200 / 5,000 / 10,000 synthetic cases).</p>
   {series.length?<Chart height={250} label="Learning curves of synthetic test AUROC by cohort size" options={{grid:{left:44,right:12,top:16,bottom:48},tooltip:{trigger:'axis'},legend:{bottom:0,textStyle:{fontSize:10}},xAxis:{type:'category',data:['1200','5000','10000']},yAxis:{type:'value',scale:true,splitLine:{lineStyle:{color:'#e8edec'}}},series}}/>:<p>Learning-curve data unavailable.</p>}
   <div className="plotgrid">{plots.map(name=><img key={name} src={'/plots/'+name} alt={'Benchmark plot: '+name}/>)}</div>
  </Card>
 </div>
}

function ScoreGrid({file,derived,row}:{file:RecordData,derived:RecordData|null,row?:RecordData}){
 const precision=num(file?.precision)??num(row?.test_precision)??derived?.precision??null
 const f1=num(file?.f1_score)??num(row?.test_f1)??derived?.f1??null
 const balAcc=num(file?.balanced_accuracy)??num(row?.test_balanced_accuracy)??null
 return <div className="metrics mini">
  <Metric title="AUROC" value={shown(num(file?.auroc))}/>
  <Metric title="PR-AUC" value={shown(num(file?.pr_auc))}/>
  <Metric title="Sensitivity" value={shown(num(file?.sensitivity)??derived?.sensitivity??null)}/>
  <Metric title="Specificity" value={shown(num(file?.specificity)??derived?.specificity??null)}/>
  <Metric title="Precision" value={shown(precision)}/>
  <Metric title="F1 Score" value={shown(f1)}/>
  <Metric title="Brier Score" value={shown(num(file?.brier_score))}/>
  <Metric title={balAcc!=null?'Balanced Accuracy':'Classification Threshold'} value={shown(balAcc??num(file?.threshold))}/>
 </div>
}

function Matrix({cm}:{cm:RecordData|null}){
 if(!cm)return <p>Confusion counts were not stored.</p>
 return <div className="tablewrap"><table><thead><tr><th>Observed vs Predicted</th><th>Predicted Negative</th><th>Predicted Positive</th></tr></thead><tbody><tr><td>Observed Negative</td><td>{cm.tn}</td><td>{cm.fp}</td></tr><tr><td>Observed Positive</td><td>{cm.fn}</td><td>{cm.tp}</td></tr></tbody></table></div>
}

function Threshold({sweep}:{sweep:RecordData[]}){
 const points=sweep.map(s=>[num(s.threshold),num(s.sensitivity),num(s.specificity)]).filter(p=>p.every(v=>v!=null)) as number[][]
 if(points.length<2)return <p>Threshold sweep data is unavailable for the baseline model.</p>
 return <Chart height={220} label="Out-of-fold threshold sweep for sensitivity and specificity" options={{grid:{left:44,right:12,top:16,bottom:36},tooltip:{trigger:'axis'},legend:{bottom:0},xAxis:{type:'value',name:'Threshold',nameLocation:'middle',nameGap:22},yAxis:{type:'value',min:0,max:1},series:[{type:'line',name:'Sensitivity',showSymbol:false,data:points.map(p=>[p[0],p[1]])},{type:'line',name:'Specificity',showSymbol:false,data:points.map(p=>[p[0],p[2]])}]}}/>
}
