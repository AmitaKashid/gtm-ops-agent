const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('docs/index.html','utf8'),script=html.split('<script>').at(-1).split('</script>')[0];
const elements={},el=id=>elements[id] ||= {value:'',textContent:'',innerHTML:'',disabled:false,style:{},classList:{add(){},remove(){}},replaceChildren(){this.innerHTML='';}};
const document={getElementById:el,querySelectorAll:()=>[],addEventListener:(event,fn)=>{if(event==='DOMContentLoaded')fn();},createElement:()=>({})};
let sent;
const fetch=async (url,options)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'healthy'}:(sent=JSON.parse(options.body),{result:{candidates:1,checks_count:1,note:'No CRM changes made.',records:[{record_number:1,owner_returned:false,stage_returned:true,amount_returned:true,verification_checks:['Verify owner.']}]}})});
const c=vm.createContext({document,window:{GTM_API_URL:'https://demo.example/'},location:{hostname:'amitakashid.github.io',origin:'https://amitakashid.github.io'},fetch,Date,console,alert(){}});vm.runInContext(script,c);
(async()=>{el('hubspot-presence').value=JSON.stringify([{owner_returned:false,stage_returned:true,amount_returned:true,last_modified_returned:true}]);await c.runHubspotInsights();assert.equal(sent.records.length,1);assert.match(el('hubspot-insight-output').innerHTML,/Verify owner/);assert.match(el('hubspot-insight-output').innerHTML,/No CRM changes made/);console.log('HubSpot fictional presence review passed');})().catch(err=>{console.error(err);process.exit(1)});
