'use strict';
const clone=v=>JSON.parse(JSON.stringify(v));
const key='1'.repeat(64),setKey='a'.repeat(64);
const input={fillId:1,A:{kind:'literal',value:27},B:{kind:'literal',value:30},roles:{u:'secondary',v:'primary'}};
const dim=(value)=>({source:{kind:'literal',value},effective:String(value),unit:'mm',name:'明設尺寸',cardName:null,fieldName:null,path:'literal'});
const frame={origin:['0','0','0'],U:'+X',V:'+Y',N:'+Z'};
function state(host=false){return {
  finishSurfaces:[{id:1,name:'測試完成面',boundaryId:1,frame,structureSide:1,obstacles:[],derived:{n:'+Z',region:{outline:[['0','0'],['300','0'],['300','300'],['0','300']],holes:[]},obstacles:[]}}],
  panelFills:[{definition:{id:1,finishSurfaceId:1,panel:{id:'panel',version:1},lengthAlong:'u',origin:[0,0],gap:3,pattern:'straight',threshold:{parameterId:1,fieldId:1}},derived:{tileCount:0,fragmentCount:0,wholeCount:0,cutCount:0,thickness:'10',tiles:[],obstacles:[],seamLines:[],effectiveSeams:[],nonSeams:[],support:[],threshold:{num:'8',den:'1'},derivedPlacement:host?0:null}}],
  derivedPlacements:host?[{id:0,definition:{id:0,fillId:1,h:{kind:'literal',value:30}},derived:{h:'30',frame,components:[]}}]:[],
  fillGrids:host?[{id:0,definition:{id:0,hostId:0,fillId:1,mainAlong:'u'},derived:{indexSpace:'lattice',bandIndexSpace:'panel-row',side:1,staggerAxis:null,staggerDelta:'0',axes:{u:{baseCoordinate:'101',pitch:'103',baseIndex:'0'},v:{baseCoordinate:'101',pitch:'103',baseIndex:'0'}}}}]:[]
};}
function view(phase='ANALYSIS',selected=[]){return {schema:'panel-fill-builder-workspace/1',revision:'12',setKey,generation:'1',phase,selected,completeForScope:true,input:{fillId:1,primaryAlong:'u',A:dim(27),B:dim(30)},host:{id:0,created:true,h:dim(30)},grid:{id:0,created:true,mainAlong:'u'},timbers:[],uiContract:{schema:'panel-fill-workspace/1',revision:'12',supportedActions:['read','edit-definitions','read-layout','read-support','create-from-fill-grid','suggest-timbers'],completeForScope:true,errors:[],scope:{finishSurfaceIds:[1],fillIds:[1],fillGridIds:[0]},before:state(false),after:state(true)}};}
function entry(){return {key,phase:'seam-secondary',selectable:true,selected:false,valid:true,role:'secondary',axis:'v',source:{edgeKey:null,lineAxis:'u',k:'0',band:null,range:['0','300'],through:'150'},geometry:{rect:['101','0','128','300'],length:'300'},duplicateOf:null,diagnostics:[]};}
function suggestion(){return {ok:true,schema:'panel-fill-builder-suggestions/1',revision:'12',setKey,generation:'1',valid:true,confirmable:false,token:null,complete:false,intent:{schema:'panel-fill-builder-suggest/1',expectedRevision:'12',input,pre:[],post:[]},entries:[entry()],omissions:[],appView:view()};}
function preview(token=7){const appView=view('SELECTED',[key]);appView.timbers=[{id:1,before:null,after:{role:'secondary',A:dim(27),B:dim(30),geometry:{surface:0,centerline:'101',length:'300',u:'101',v:'0',dir:'+v',side:'+n',A:'27',B:'30',origin:['101','0','0'],axes:[['0','1','0'],['1','0','0'],['0','0','1']]}}}];return {ok:true,preview:{schema:'panel-fill-builder-preview/1',valid:true,token,revision:'12',phase:'SELECTED',candidateIdsAreTemporary:true,beforeScene:'before',afterScene:'after',entries:[{...entry(),selected:true}],omissions:[],createdDefinitions:[{tempKey:'r45:'+key,kind:'timber',candidateId:1}],reusedDefinitions:[],idMap:null,dependencies:{timbers:[],guides:[]},violations:[],appView}};}

module.exports={key,input,state,suggestion,preview};
