import {useEffect,useRef} from 'react'
import * as ec from 'echarts/core'
import {BarChart,GaugeChart,LineChart} from 'echarts/charts'
import {GridComponent,TooltipComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'

ec.use([BarChart,GaugeChart,LineChart,GridComponent,TooltipComponent,SVGRenderer])

const axis={axisLabel:{color:'#677583',fontSize:10},axisLine:{lineStyle:{color:'#ddd'}},splitLine:{lineStyle:{color:'#e8edec'}}}

export function Chart({options,label,height=155}:{options:ec.EChartsCoreOption,label:string,height?:number}){
 const ref=useRef<HTMLDivElement>(null)
 useEffect(()=>{const el=ref.current;if(!el)return;const chart=ec.init(el,undefined,{renderer:'svg'});chart.setOption({...options,animation:false});const observer=new ResizeObserver(()=>chart.resize());observer.observe(el);return()=>{observer.disconnect();chart.dispose()}},[options])
 return <div ref={ref} role="img" aria-label={label} style={{width:'100%',height}}/>
}

export function Gauge({score}:{score:number|null}){
 return <div className="gauge"><Chart label={score===null?'Checklist incomplete':score+' of seven points'} height={125} options={{series:[{type:'gauge',startAngle:180,endAngle:0,min:0,max:7,radius:'145%',center:['50%','86%'],axisLine:{lineStyle:{width:12,color:[[1,'#e4eae8']]}},progress:{show:score!==null,width:12,itemStyle:{color:'#5f9d96'}},pointer:{show:false},axisTick:{show:false},axisLabel:{show:false},splitLine:{show:false},detail:{show:false},data:[{value:score??0}]}]}}/><strong>{score??'—'} <small>/ 7</small></strong></div>
}

export function Trend({rows,field='heart_rate_bpm',seriesName='Heart Rate (beats/min)',unit='beats/min'}:{rows:Record<string,any>[],field?:string,seriesName?:string,unit?:string}){
 const points=rows.filter(r=>Number.isFinite(Number(r[field]))&&r[field]!=null&&Number.isFinite(Date.parse(r.timestamp))).map(r=>[Date.parse(r.timestamp),Number(r[field])]).sort((a,b)=>a[0]-b[0])
 if(!points.length)return <p className="empty">No {seriesName.toLowerCase()} samples recorded.</p>
 return <Chart label={points.length+' '+seriesName+' samples, latest '+points.at(-1)![1]+' '+unit} options={{grid:{left:40,right:14,top:20,bottom:32},tooltip:{trigger:'axis'},xAxis:{type:'time',axisLabel:{color:'#677583',fontSize:10},axisLine:{lineStyle:{color:'#ddd'}}},yAxis:{type:'value',scale:true,splitNumber:3,axisLabel:{fontSize:10},splitLine:{lineStyle:{color:'#e8edec'}}},series:[{type:'line',name:seriesName,data:points,showSymbol:points.length<4,symbolSize:5,lineStyle:{width:2},itemStyle:{color:'#30887f'}}]}}/>
}

export function Spark({rows,field,label,unit}:{rows:Record<string,any>[],field:string,label:string,unit:string}){
 const points=rows.filter(r=>Number.isFinite(Number(r[field]))&&r[field]!=null&&Number.isFinite(Date.parse(r.timestamp))).map(r=>[Date.parse(r.timestamp),Number(r[field])]).sort((a,b)=>a[0]-b[0])
 if(!points.length)return <div><small>{label}</small><p>No samples recorded.</p></div>
 return <div><small>{label} · Latest: {points.at(-1)![1]} {unit}</small><Chart height={78} label={points.length+' '+label+' samples'} options={{grid:{left:34,right:8,top:8,bottom:16},xAxis:{type:'time',show:false},yAxis:{type:'value',scale:true,splitNumber:2,axisLabel:{fontSize:9},splitLine:axis.splitLine},series:[{type:'line',name:label,data:points,showSymbol:false,lineStyle:{width:1.5},itemStyle:{color:'#30887f'}}]}}/></div>
}

export function XyLine({points,label,diagonal=false,xName,yName}:{points:[number,number][],label:string,diagonal?:boolean,xName:string,yName:string}){
 if(points.length<2)return <p>Curve data is unavailable in the stored evaluation file.</p>
 return <Chart height={220} label={label} options={{grid:{left:44,right:12,top:16,bottom:38},tooltip:{trigger:'axis'},xAxis:{type:'value',name:xName,min:0,max:1,nameLocation:'middle',nameGap:24,...axis},yAxis:{type:'value',name:yName,min:0,max:1,nameLocation:'middle',nameGap:30,splitLine:axis.splitLine,axisLabel:axis.axisLabel},series:[{type:'line',name:label,data:points,showSymbol:false,lineStyle:{width:2},itemStyle:{color:'#30887f'}},...(diagonal?[{type:'line' as const,name:'Reference Diagonal',data:[[0,0],[1,1]],showSymbol:false,lineStyle:{type:'dashed' as const,width:1,color:'#9aa8a6'},tooltip:{show:false}}]:[])]}}/>
}

export function Bars({items,label}:{items:{name:string,value:number}[],label:string}){
 if(!items.length)return <p>No stored values for this chart.</p>
 return <Chart height={Math.max(160,items.length*28+24)} label={label} options={{grid:{left:156,right:16,top:8,bottom:24},tooltip:{trigger:'axis'},xAxis:{type:'value',axisLabel:{fontSize:10},splitLine:axis.splitLine},yAxis:{type:'category',data:items.map(i=>i.name),axisLabel:{fontSize:10,width:144,overflow:'truncate'}},series:[{type:'bar',name:label,data:items.map(i=>i.value),barWidth:9,itemStyle:{color:'#5f9d96'}}]}}/>
}
