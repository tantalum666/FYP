const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const source=fs.readFileSync(require('path').join(__dirname,'../../../desk-companion/frontend/src/workspace/media/station/app.js'),'utf8');
const code=source.slice(source.indexOf('function updateModeUI()'),source.indexOf('function renderMarkerPositions('));
let value='image',label='桌面定位 · 毫米坐标';let writes={value:0,option:0};const elements={};
const select={options:[{},{}]};Object.defineProperty(select,'value',{get:()=>value,set:v=>{writes.value++;value=v;}});Object.defineProperty(select.options[1],'textContent',{get:()=>label,set:v=>{writes.option++;label=v;}});elements.coordinateMode=select;
const ctx={coordinateMode:'image',layout:{reference_layout_mode:'l_shape',three_reference_method:'affine_approx',use_id3_reference:true,table_width_mm:1000,table_depth_mm:470},currentFrameSize:[1600,900],$:id=>elements[id]??(elements[id]={})};vm.createContext(ctx);vm.runInContext(code,ctx);
ctx.updateModeUI();assert.equal(label,'广角三牌 · 近似厘米');assert.equal(value,'image');
writes={value:0,option:0};for(let i=0;i<100;i++){ctx.updateModeUI();ctx.updateFrameSizeUI();}
assert.deepEqual(writes,{value:0,option:0});assert.equal(elements.tableSize.textContent,'1600 × 900 px');
// A genuine state change updates the select once. Subsequent frames never reset it.
ctx.coordinateMode='table';ctx.updateModeUI();assert.equal(value,'table');assert.deepEqual(writes,{value:1,option:0});
writes={value:0,option:0};for(let i=0;i<100;i++){ctx.updateModeUI();ctx.updateFrameSizeUI();}assert.deepEqual(writes,{value:0,option:0});assert.equal(elements.xUnit.textContent,'cm');
ctx.coordinateMode='image';ctx.updateModeUI();assert.equal(value,'image');assert.equal(label,'广角三牌 · 近似厘米');assert.equal(elements.xUnit.textContent,'px');
const frame=source.slice(source.indexOf('function renderFrame(result)'),source.indexOf('async function analyzeCanvas('));assert(!frame.includes('updateModeUI()'));assert(frame.includes('updateFrameSizeUI()'));
const result={passed:true,repeated_updates:200,redundant_select_value_writes:0,redundant_option_text_writes:0,mode_switch_updates_once:true,configured_label_stable_in_pixel_mode:true,units_switch_between_px_and_cm:true,frame_renderer_does_not_touch_mode_control:true};fs.writeFileSync(require('path').join(__dirname,'select-results.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
