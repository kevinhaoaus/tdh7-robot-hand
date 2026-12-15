import fs from 'node:fs/promises';
import path from 'node:path';
import {FileBlob, SpreadsheetFile} from '@oai/artifact-tool';

const root = process.argv[2];
const wb = await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(root, 'bom/TDH7_BOM.xlsx')));
const sheet = wb.worksheets.getItem('BOM');
if (process.argv.includes('--inspect')) {
  const png = await wb.render({sheetName:'BOM', range:'A1:J10', scale:1});
  await fs.writeFile('/tmp/tdh7-bom-before.png', new Uint8Array(await png.arrayBuffer()));
  console.log((await wb.inspect({kind:'table', range:'BOM!A1:J8', tableMaxRows:8, tableMaxCols:10, maxChars:1600})).ndjson);
  process.exit(0);
}
const rows = JSON.parse(await fs.readFile(path.join(root, 'bom/bom_items.json'), 'utf8'));
const prints = JSON.parse(await fs.readFile(path.join(root, 'bom/printed_parts.json'), 'utf8'));
const start=4, last=start+rows.length-1, total=last+2;
const allowances=JSON.parse(await fs.readFile(path.join(root,'bom/budget_allowances.json'),'utf8'));
// Preserve the existing purchase columns. Each fallback is per purchase unit.
sheet.getRange('A4:L100').clear({applyTo:'contents'});
sheet.getRange('A1').values=[['TDH-7 arm build BOM (USD estimates)']];
sheet.getRange('A2').values=[['Enter a unit price in F to replace its allowance. Use 0 for items you own. Quantities count units or packs as listed.']];
sheet.getRange('K3:L3').values=[['Fallback per unit (USD)','Applied allowance (USD)']];
sheet.getRange('K3:L3').format={fill:'#D9E1F2',font:{name:'Arial',size:10,bold:true},wrapText:true};
sheet.getRange('K3:L3').format.columnWidth=18;
for (let i=0;i<rows.length;i++) {
  const [cat,item,spec,qty,unit,supplier,url,basis]=rows[i], r=start+i;
  sheet.getRange(`A${r}:J${r}`).values=[[i+1,cat,item,spec,qty,unit,null,supplier,url,basis]];
  sheet.getRange(`G${r}`).formulas=[[`=IF(COUNT(E${r})=0,"QTY",IF(E${r}=0,0,IF(COUNT(F${r}),E${r}*F${r},"QUOTE")))`]];
  sheet.getRange(`K${r}`).values=[[allowances[item]??null]];
  sheet.getRange(`L${r}`).formulas=[[`=IF(B${r}="Excluded filament",0,IF(G${r}="QTY","MISSING",IF(G${r}="QUOTE",IF(COUNT(K${r}),E${r}*K${r},"MISSING"),0)))`]];
}
sheet.getRange(`K4:L${last}`).setNumberFormat('$#,##0.00');
sheet.getRange(`L4:L${last}`).conditionalFormats.clear();
sheet.getRange(`L4:L${last}`).conditionalFormats.add('containsText',{text:'MISSING',format:{fill:'#FCE0DC'}});
sheet.getRange(`E4:E${last}`).dataValidation={rule:{type:'whole',operator:'greaterThanOrEqual',formula1:0}};
for(const col of ['F','K']) sheet.getRange(`${col}4:${col}${last}`).dataValidation={rule:{type:'decimal',operator:'greaterThanOrEqual',formula1:0}};
const summaries=[
 ['Priced subtotal, budget scope', `=SUMIF(B${start}:B${last},"<>Excluded filament",G${start}:G${last})`],
 ['Lines missing price or quantity', `=COUNTIFS(B${start}:B${last},"<>Excluded filament",G${start}:G${last},"QUOTE")+COUNTIFS(B${start}:B${last},"<>Excluded filament",G${start}:G${last},"QTY")`],
 ['Complete purchase total', `=IF(G${total+1}>0,"INCOMPLETE",G${total})`],
 ['Budget cap',600],
 ['Parts margin before reserve',`=IF(COUNT(G${total+2}:G${total+3})=2,G${total+3}-G${total+2},"INCOMPLETE")`],
 ['Within cap including reserve?',`=IF(COUNT(G${total+2},G${total+10})=2,IF(G${total+10}>=0,"YES","NO"),"INCOMPLETE")`],
 ['Applied allowances',`=SUM(L${start}:L${last})`],
 ['Planned parts cost',`=IF(COUNTIF(L${start}:L${last},"MISSING"),"INCOMPLETE",G${total}+G${total+6})`],
 ['Shipping / tax reserve',40],
 ['Planned spend incl. reserve',`=IF(COUNT(G${total+7}:G${total+8})=2,G${total+7}+G${total+8},"INCOMPLETE")`],
 ['Planning margin to cap',`=IF(COUNT(G${total+3},G${total+9})=2,G${total+3}-G${total+9},"INCOMPLETE")`]
];
for(let i=0;i<summaries.length;i++) {
  const r=total+i,[label,value]=summaries[i];
  sheet.getRange(`C${r}`).values=[[label]];
  if(typeof value==='string'&&value.startsWith('=')) sheet.getRange(`G${r}`).formulas=[[value]];
  else sheet.getRange(`G${r}`).values=[[value]];
}
sheet.getRange(`A4:L${last}`).format.font={name:'Arial',size:10,color:'#222222',bold:false};
sheet.getRange(`K4:K${last}`).format.font.color='#0000FF';
sheet.getRange(`I4:I${last}`).format.font={color:'#0563C1',underline:'single'};
sheet.getRange(`E4:F${last}`).format.font.color='#0000FF';
sheet.getRange(`A4:L${last}`).format.verticalAlignment='top';
sheet.getRange(`B4:D${last}`).format.wrapText=true;
sheet.getRange(`H4:J${last}`).format.wrapText=true;
sheet.getRange(`F4:G${last}`).setNumberFormat('$#,##0.00');
sheet.getRange(`C${total}:G${total+5}`).format.font={name:'Arial',size:10,bold:true};
sheet.getRange(`G${total}:G${total+5}`).setNumberFormat('$#,##0.00');
sheet.getRange(`G${total+1}`).setNumberFormat('0');
sheet.getRange(`G${total+5}`).setNumberFormat('General');
sheet.getRange(`G${total+3}`).format.font.color='#0000FF';
sheet.getRange('A1:J2').format.rowHeight=23;
sheet.getRange('A3:J3').format.rowHeight=32;
sheet.getRange('A3:J3').format.wrapText=true;
sheet.getRange(`A4:J${last}`).format.autofitRows();
sheet.getRange(`G4:G${last}`).conditionalFormats.clear();
sheet.getRange(`G4:G${last}`).conditionalFormats.add('containsText',{
 text:'QUOTE',format:{fill:'#FFF2CC',font:{color:'#9C6500'}}});
sheet.getRange(`C${total+12}`).values=[['Prices retain historical estimates unless stated. Blank required prices prevent a complete total.']];
sheet.getRange(`C${total+13}`).values=[['The default budget excludes the robot, camera, filament, Raspberry Pi and tools. Enabling optional rows adds their cost.']];
sheet.getRange(`C${total+15}`).values=[['If a line shows MISSING, enter the quantity and either a unit price or a fallback amount per unit.']];
sheet.getRange(`C${total}:G${total+10}`).format.font={name:'Arial',size:10};
sheet.getRange(`C${total+9}:G${total+10}`).format.fill='#D9E1F2';
sheet.getRange(`C${total+9}:G${total+10}`).format.font.bold=true;
sheet.getRange(`G${total+8}`).format.font.color='#0000FF';
sheet.getRange(`G4:G${total+10}`).format.horizontalAlignment='right';
sheet.getRange('C3').format.columnWidth=34;
sheet.getRange('G3').format.columnWidth=20;
sheet.getRange(`G${total+6}:G${total+10}`).setNumberFormat('$#,##0.00');
sheet.freezePanes.freezeRows(3);
let ps;
try { ps=wb.worksheets.getItem('Printed parts'); } catch { /* new schedule */ }
if(!ps) ps=wb.worksheets.add('Printed parts');
ps.getRange('A1:H100').clear({applyTo:'contents'});
ps.getRange('A1').values=[['Printed parts by build. Choose either the arm or the stand quantities. Mass estimates exclude waste.']];
ps.getRange('A3:H3').values=[['Part','Arm qty','Material','Stand qty','STL file','g each','Arm (g)','Stand (g)']];
const end=prints.length+3;
ps.getRange(`A4:F${end}`).values=prints;
ps.getRange(`G4:H${end}`).formulas=prints.map((_,i)=>[`=B${i+4}*F${i+4}`,`=D${i+4}*F${i+4}`]);
for(const [i,material] of ['PETG','TPU 95A'].entries()){
  const r=end+2+i;
  ps.getRange(`A${r}`).values=[[material]];
  for(const c of ['B','D','G','H']) ps.getRange(`${c}${r}`).formulas=[[`=SUMIF($C$4:$C$${end},$A${r},${c}$4:${c}$${end})`]];
}
ps.getRange(`A1:H${end+3}`).format.font={name:'Arial',size:10};
ps.getRange(`F4:H${end+3}`).setNumberFormat('0.0');
ps.getRange(`A${end+2}:H${end+3}`).format.fill='#D9E1F2';
ps.getRange('A1').format.font.bold=true;
ps.getRange('A3:H3').format={fill:'#D9E1F2',font:{name:'Arial',size:10,bold:true}};
ps.getRange('F3:H3').format.columnWidth=13;
for(const [col,width] of [['A',32],['B',11],['C',13],['D',20],['E',45]]) ps.getRange(`${col}:${col}`).format.columnWidth=width;
ps.getRange(`A3:E${prints.length+3}`).format.rowHeight=21;
ps.freezePanes.freezeRows(3);
wb.recalculate();
// Exercise quantity and blank-price behavior, then restore all user-facing inputs.
const original=sheet.getRange('E4').values[0][0];
sheet.getRange('E4').values=[[original+1]];
wb.recalculate();
const changed=sheet.getRange('G4').values[0][0];
const price=rows[0][4];
if(Math.abs(changed-(original+1)*price)>1e-7) throw Error('Servo quantity does not recalculate');
sheet.getRange('E4').values=[[original]];
wb.recalculate();
const known=rows.reduce((n,r)=>n+(typeof r[4]==='number'&&r[0]!=='Excluded filament'?r[3]*r[4]:0),0);
if(Math.abs(sheet.getRange(`G${total}`).values[0][0]-known)>1e-7) throw Error('Subtotal mismatch');
// Reprice one unquoted item. A zero price means it is already on hand.
const pending=rows.findIndex(([cat,,,,price],i)=>cat!=='Excluded filament' && rows[i][3]>0 && price===null);
if(pending>=0){
  if(sheet.getRange(`G${total+2}`).values[0][0]!=='INCOMPLETE') throw Error('Missing price was hidden');
  const [,item,,qty]=rows[pending], row=start+pending;
  const priceCell=sheet.getRange(`F${row}`), fallback=sheet.getRange(`K${row}`);
  const spend=()=>sheet.getRange(`G${total+9}`).values[0][0];
  const initial=spend();
  if(typeof initial==='number'){
    for(const quote of [0,11.75]){
      priceCell.values=[[quote]];
      wb.recalculate();
      if(typeof spend()!=='number'||Math.abs(spend()-initial-qty*(quote-allowances[item]))>1e-6)
        throw Error('A unit quote must replace the allowance');
    }
    priceCell.clear({applyTo:'contents'});
    fallback.clear({applyTo:'contents'});
    wb.recalculate();
    if(spend()!=='INCOMPLETE') throw Error('Missing allowance hidden');
    fallback.values=[[allowances[item]]];
    wb.recalculate();
    if(spend()!==initial) throw Error('Failed to restore budget');
  }
}
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!', options:{useRegex:true,maxResults:20},maxChars:1500})).ndjson);
for(const [tag,range] of [['top','A1:L9'],['power','A10:L27'],['hardware',`A28:L${Math.min(last,39)}`],['mounts',`A38:L${last}`],['total',`C${total}:J${total+15}`]]) {
  const png=await wb.render({sheetName:'BOM',range,scale:1});
  await fs.writeFile(`/tmp/tdh7-bom-${tag}.png`,new Uint8Array(await png.arrayBuffer()));
}
const printPreview=await wb.render({sheetName:'Printed parts',range:`A1:H${end+3}`,scale:1});
await fs.writeFile('/tmp/tdh7-bom-printed.png',new Uint8Array(await printPreview.arrayBuffer()));
const out=await SpreadsheetFile.exportXlsx(wb);
await out.save(path.join(root,'bom/TDH7_BOM.xlsx'));
console.log(JSON.stringify({rows:rows.length,knownPriceSubtotal:known,missingPrices:sheet.getRange(`G${total+1}`).values[0][0]}));
