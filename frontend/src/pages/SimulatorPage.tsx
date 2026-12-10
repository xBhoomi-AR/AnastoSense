import {useState} from 'react'
import {Link} from 'react-router-dom'
import scenarios from '../../../demo/scenarios.json'
import {Spark,Trend} from '../Charts'
import {Button} from '../components/ui/button'
import {Card} from '../components/ui/card'
import {api,display,useResource} from '../data'

export function SimulatorPage({id,revision,changed}:{id:string,revision:number,changed:()=>void}){
 const [scenario,set]=useState('stable'),[step,next]=useState(0),[msg,setMsg]=useState(''),[busy,setBusy]=useState(false)
 const surv=useResource('surveillance/'+id,revision),history=useResource('sensors/history/'+id,revision)
 const state=surv.data?.integrated_research_summary
 const bp=surv.data?.secondary_systemic?.blood_pressure

 async function run(count:number){
  setBusy(true);setMsg('')
  let current=step
  try{
   let last='No sample generated'
   for(let i=0;i<count;i++){
    const r=await api('sensors/simulator/step',{case_id:id,device_id:'SIM-'+id,step:current,scenario,seed:42})
    current+=1
    last=display(r.status)+' · '+(r.packet?.timestamp||'No Sample')
   }
   next(current);changed();setMsg(last+' · Simulated Packet')
  }catch(e){next(current);changed();setMsg((e as Error).message)}finally{setBusy(false)}
 }

 const rows=history.data?.readings||[]
 return <div className="split">
  <Card>
   <h2>Scenario Simulator</h2>
   <p>Generates deterministic synthetic postoperative measurement packets for the active fictional case. Nothing on this screen represents physical bedside hardware or live patient telemetry.</p>
   <label className="field">Demonstration Scenario<select value={scenario} onChange={e=>set(e.target.value)}>{scenarios.scenarios.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
   <p>Simulation Channel: SIM-{id} · Step {step} · Expected Scenario State: {display(scenarios.scenarios.find(s=>s.id===scenario)?.expected_state)}.</p>
   <div className="actions"><Button disabled={busy} onClick={()=>run(1)}>Generate Simulated Sample</Button><Button variant="outline" disabled={busy} onClick={()=>run(4)}>Run Four Simulated Steps</Button><Link to="/diagnosis/examination">Review General Examination →</Link></div>
   {msg&&<p role="status">{msg}</p>}
  </Card>

  <Card>
   <h2>Simulation Status</h2>
   <strong>{display(state?.state_level)||'Awaiting Case Summary'}</strong>
   <p>Explicit fictional scenario state. Simulated measurements are labelled separately from Drain Fluid Amylase (DFA), which remains investigational and unmeasured.</p>
   <div className="row"><span>Simulated Blood Pressure (BP)</span><b>{bp?.formatted||'Unavailable'}</b></div>
   {state?.contributors?.slice(0,4).map((c:Record<string,string>)=><div className="row" key={c.detail}><span>{display(c.severity)}</span><b>{c.detail}</b></div>)}
   <small>Simulated Examination &amp; Fluid Trends</small>
   <Trend rows={rows} field="heart_rate_bpm" seriesName="Heart Rate (beats/min)" unit="beats/min"/>
   <div className="sparkgrid">
    <Spark rows={rows} field="temperature_c" label="Body Temperature" unit="°C"/>
    <Spark rows={rows} field="spo2_percent" label="Peripheral Oxygen Saturation (SpO₂)" unit="%"/>
    <Spark rows={rows} field="turbidity_relative" label="Relative Turbidity" unit="relative"/>
   </div>
  </Card>
 </div>
}
