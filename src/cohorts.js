export function cohortSeries(days) {
  return [['New addresses','new'],['180d returning','returning180d'],['Recently active','other'],['Unknown history','unknown']].map(([name,key])=>({
    name,type:'line',data:days.map(d=>d.status!=='complete'||!d.cohorts?null:
      key==='other'||key==='unknown'?d.cohorts.counts[key]:d.cohorts[key])
  }));
}
export function cohortCell(count, total) {
  return count==null?'Unknown':`${count.toLocaleString('en-US')} · ${total?(count/total*100).toFixed(1)+'%':'—'}`;
}
