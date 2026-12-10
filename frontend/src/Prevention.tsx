import {Link,useLocation} from 'react-router-dom'
import {Card} from './components/ui/card'
import {display,useResource,type RecordData} from './data'

const PHASE_TABS:[string,string][]=[
 ['','All Phases'],
 ['preoperative','Preoperative Evidence'],
 ['intraoperative','Intraoperative Evidence'],
 ['postoperative','Postoperative Evidence'],
 ['innovation','Innovation Hub']
]

export function Prevention(){
 const {data,error}=useResource('prevention/topics'),{pathname,state}=useLocation()
 if(!data)return <p role="status">{error||'Loading prevention library…'}</p>
 const section=pathname.split('/')[2]||''
 const topic=data.topics.find((t:RecordData)=>pathname==='/prevention/topics/'+t.topic_id)
 const img=(id:string)=>'/art/'+(id==='topic-intraop-biomaterials'?'featured-hydrogel':id)+'.svg'

 if(topic){
  const labelMap:[string,string][]=[
   ['research_findings','Research Findings'],
   ['evidence_maturity','Evidence Maturity'],
   ['limitations','Study Limitations'],
   ['innovation','Biomaterial & Translational Scope']
  ]
  return <Card>
   <Link to={'/prevention/'+topic.phase}>← Back to {display(topic.phase)} Evidence</Link>
   <h2>{topic.title}</h2>
   <p>{topic.short_intro}</p>
   <img className="illustration" src={img(topic.svg_id)} alt={topic.labelled_concept}/>
   {labelMap.map(([k,heading])=>topic[k]?<div key={k}><h3>{heading}</h3><p>{topic[k]}</p></div>:null)}
  </Card>
 }

 const topics=data.topics.filter((t:RecordData)=>section==='innovation'?['intraop-biomaterials','postop-regenerative'].includes(t.topic_id):t.phase===section)
 return <>
  {state?.notice&&<p className="notice" role="status">{state.notice}</p>}
  <div className="tabs">{PHASE_TABS.map(([s,label])=><Link key={label} className={section===s?'selected':''} to={'/prevention'+(s?'/'+s:'')}>{label}</Link>)}</div>
  <div className="grid3">
   {(section?topics:data.phases).map((t:RecordData)=><Link key={t.topic_id||t.phase_id} className="card story" to={t.topic_id?'/prevention/topics/'+t.topic_id:'/prevention/'+t.phase_id}><img src={img(t.svg_id)} alt=""/><div className="eyebrow">{t.evidence_maturity||'Perioperative Phase'}</div><h2>{t.title}</h2><p>{t.short_intro||t.summary}</p><strong>Explore {t.topic_id?'Topic':'Phase'} →</strong></Link>)}
  </div>
 </>
}
