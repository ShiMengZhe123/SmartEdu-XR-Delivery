import { Vector3 } from "three";

// A half-meter grid stays independent of framerate and reuses the runtime collision check.
export function localHistoryRoute(position, destination, collidesAt, extents=[-14,14,-42,21.5], exact=false) {
  const step=.5;
  const [minX,maxX,minZ,maxZ]=extents;
  const width=Math.floor((maxX-minX)/step)+1, height=Math.floor((maxZ-minZ)/step)+1;
  const center=index=>new Vector3(minX+(index%width)*step,exact ? position.y : 1.7,minZ+Math.floor(index/width)*step);
  const index=(x,z)=>{
    const column=Math.round((x-minX)/step),row=Math.round((z-minZ)/step);
    return column>=0 && column<width && row>=0 && row<height ? column+row*width : -1;
  };
  const near=index(position.x,position.z);
  const goal=index(destination[0],destination[1]);
  if(near<0 || near>=width*height || goal<0 || goal>=width*height) return [];
  const segmentClear=(a,b)=>{
    const count=exact ? Math.max(1,Math.ceil(a.distanceTo(b)/.12)) : 5;
    for(let sample=1;sample<=count;sample++) if(collidesAt(a.clone().lerp(b,sample/count)))return false;
    return true;
  };
  const destinationPoint=exact ? new Vector3(destination[0],position.y,destination[1]) : null;
  if(exact && segmentClear(position,destinationPoint))return [destinationPoint];
  const candidates=[];
  for(let row=-2;row<=2;row++){
    for(let column=-2;column<=2;column++){
      const x=near%width+column,z=Math.floor(near/width)+row;
      if(x<0 || x>=width || z<0 || z>=height)continue;
      const value=x+z*width;
      if(value>=0 && value<width*height && segmentClear(position,center(value)))candidates.push(value);
    }
  }
  candidates.sort((left,right)=>position.distanceToSquared(center(left))-position.distanceToSquared(center(right)));
  const start=candidates[0];
  if(start===undefined)return [];
  const previous=new Int32Array(width*height).fill(-2);
  const queue=[start];
  previous[start]=-1;
  let at=-1;
  for(let cursor=0;cursor<queue.length;cursor++){
    const a=queue[cursor];
    const aPoint=center(a);
    if(aPoint.distanceToSquared(center(goal))<=1 && (!exact || segmentClear(aPoint,destinationPoint))){at=a;break}
    const column=a%width, row=Math.floor(a/width);
    const neighbors=[];
    if(column>0)neighbors.push(a-1);
    if(column<width-1)neighbors.push(a+1);
    if(row>0)neighbors.push(a-width);
    if(row<height-1)neighbors.push(a+width);
    for(const b of neighbors){
      if(previous[b]!==-2)continue;
      const point=center(b);
      if(!segmentClear(aPoint,point))continue;
      previous[b]=a;
      queue.push(b);
    }
  }
  if(at<0)return [];
  const route=exact ? [destinationPoint] : [];
  while(at>=0){route.push(center(at));at=previous[at]}
  return route.reverse();
}
