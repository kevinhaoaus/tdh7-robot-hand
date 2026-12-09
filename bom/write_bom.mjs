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
// Preserve the existing single-sheet layout, column order, header and input colors.
sheet.getRange('A4:J100').clear({applyTo:'contents'});
sheet.getRange('A1').values=[['TDH-7 arm build BOM — revised 3 Dec 2026; USD estimates, excluding tax/shipping']];
sheet.getRange('A2').values=[['Qty = purchase units/packs. Optional items have Qty 0. Target $300–$600 excluding GoPro and filament. Blank prices need quotes.']];
for (let i=0;i<rows.length;i++) {
  const [cat,item,spec,qty,unit,supplier,url,basis]=rows[i], r=start+i;
  sheet.getRange(`A${r}:J${r}`).values=[[i+1,cat,item,spec,qty,unit,null,supplier,url,basis]];
  sheet.getRange(`G${r}`).formulas=[[`=IF(E${r}=0,0,IF(ISNUMBER(F${r}),E${r}*F${r},"QUOTE"))`]];
}
const allowances=JSON.parse(await fs.readFile(path.join(root,'bom/budget_allowances.json'),'utf8'));
const allowanceTotal=Object.values(allowances).reduce((a,b)=>a+b,0);
const summaries=[
 ['Priced subtotal, budget scope', `=SUMIF(B${start}:B${last},"<>Excluded filament",G${start}:G${last})`],
 ['Required lines needing a price', `=COUNTIF(G${start}:G${last},"QUOTE")`],
 ['Complete purchase total', `=IF(G${total+1}>0,"INCOMPLETE",G${total})`],
 ['Budget cap',600],
 ['Margin under cap',`=IF(G${total+1}>0,"INCOMPLETE",G${total+3}-G${total+2})`],
 ['Within budget?',`=IF(G${total+1}>0,"INCOMPLETE",IF(G${total+2}<=G${total+3},"YES","NO"))`],
 ['Allowances for unquoted lines',allowanceTotal],
 ['Planned parts cost',`=G${total}+G${total+6}`],
 ['Shipping / tax reserve',40],
 ['Planned spend incl. reserve',`=G${total+7}+G${total+8}`],
 ['Planning margin to $600',`=G${total+3}-G${total+9}`]
];
for(let i=0;i<summaries.length;i++) {
  const r=total+i,[label,value]=summaries[i];
  sheet.getRange(`C${r}`).values=[[label]];
  if(typeof value==='string'&&value.startsWith('=')) sheet.getRange(`G${r}`).formulas=[[value]];
  else sheet.getRange(`G${r}`).values=[[value]];
}
sheet.getRange(`A4:J${last}`).format.font={name:'Arial',size:10,color:'#222222',bold:false};
sheet.getRange(`E4:F${last}`).format.font.color='#0000FF';
sheet.getRange(`A4:J${last}`).format.verticalAlignment='top';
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
sheet.getRange(`G4:G${last}`).conditionalFormats.add('containsText',{
 text:'QUOTE',format:{fill:'#FFF2CC',font:{color:'#9C6500'}}});
sheet.getRange(`C${total+12}`).values=[['Prices retain historical estimates unless stated. Blank required prices prevent a complete total.']];
sheet.getRange(`C${total+13}`).values=[['Robot, GoPro camera, filament, optional Raspberry Pi and tools excluded; reserve estimates shipping/tax. Frame/mount hardware is listed.']];
sheet.getRange(`C${total+15}`).values=[['Unquoted-line planning allowances (not supplier quotes)']];
for(const [i,[name,amount]] of Object.entries(Object.entries(allowances))) { const r=total+16+Number(i); sheet.getRange(`C${r}`).values=[[name]]; sheet.getRange(`G${r}`).values=[[amount]]; sheet.getRange(`G${r}`).setNumberFormat('$#,##0.00'); }
sheet.getRange(`G${total+6}:G${total+10}`).setNumberFormat('$#,##0.00');
sheet.freezePanes.freezeRows(3);
let ps;
try { ps=wb.worksheets.getItem('Printed parts'); } catch { /* new schedule */ }
if(!ps) ps=wb.worksheets.add('Printed parts');
ps.getRange('A1:E100').clear({applyTo:'contents'});
ps.getRange('A1').values=[['Printed parts — arm build quantities; filament excluded from build budget']];
ps.getRange('A3:E3').values=[['Part','Arm qty','Material','Optional stand qty','STL file']];
ps.getRange(`A4:E${prints.length+3}`).values=prints;
ps.getRange(`A1:E${prints.length+3}`).format.font={name:'Arial',size:10};
ps.getRange('A1').format.font.bold=true;
ps.getRange('A3:E3').format={fill:'#D9E1F2',font:{name:'Arial',size:10,bold:true}};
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
if(sheet.getRange(`G${total+2}`).values[0][0]!=='INCOMPLETE') throw Error('Missing price was hidden');
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!', options:{useRegex:true,maxResults:20},maxChars:1500})).ndjson);
for(const [tag,range] of [['top','A1:J9'],['power','A10:J27'],['hardware',`A28:J${Math.min(last,39)}`],['mounts',`A38:J${last}`],['total',`C${total}:G${total+10}`]]) {
  const png=await wb.render({sheetName:'BOM',range,scale:1});
  await fs.writeFile(`/tmp/tdh7-bom-${tag}.png`,new Uint8Array(await png.arrayBuffer()));
}
const printPreview=await wb.render({sheetName:'Printed parts',range:`A1:E${prints.length+3}`,scale:1});
await fs.writeFile('/tmp/tdh7-bom-printed.png',new Uint8Array(await printPreview.arrayBuffer()));
const out=await SpreadsheetFile.exportXlsx(wb);
await out.save(path.join(root,'bom/TDH7_BOM.xlsx'));
console.log(JSON.stringify({rows:rows.length,knownPriceSubtotal:known,missingPrices:sheet.getRange(`G${total+1}`).values[0][0]}));
