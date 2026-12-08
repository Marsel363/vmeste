const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const code=fs.readFileSync(path.join(__dirname,'../static/themes.js'),'utf8'),storage=new Map(),values=new Map(),root={dataset:{},style:{setProperty:(k,v)=>values.set(k,v)}};let meta='';
const context=vm.createContext({document:{documentElement:root,querySelector:()=>({setAttribute:(k,v)=>meta=v}),dispatchEvent(){}},localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},CustomEvent:class{constructor(type){this.type=type}}});context.window=context;vm.runInContext(code,context);const t=context.VmesteThemes;
assert.equal(t.themes.length,6);assert.equal(root.dataset.theme,'lavender');
t.account({authenticated:true,user:{id:1,theme:'ocean'}});assert.equal(root.dataset.theme,'ocean');assert.equal(meta,'#25629b');
t.account({authenticated:true,user:{id:2,theme:'mint'}});assert.equal(root.dataset.theme,'mint');
t.account({authenticated:true,user:{id:1}});assert.equal(root.dataset.theme,'ocean');
t.account({authenticated:false});assert.equal(root.dataset.theme,'lavender');
t.apply('dark');assert.equal(root.style.colorScheme,'dark');assert.equal(values.get('--bg'),'#11141f');
t.apply('<script>');assert.equal(root.dataset.theme,'lavender');
function luminance(hex){const rgb=hex.slice(1).match(/../g).map(x=>parseInt(x,16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722}
function ratio(a,b){const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
for(const theme of t.themes){assert(ratio(theme.colors.text,theme.colors.card)>=4.5,theme.id+' body contrast');assert(ratio(theme.colors.muted,theme.colors.card)>=4.5,theme.id+' muted contrast');assert(ratio(theme.colors['on-accent'],theme.colors.button)>=4.5,theme.id+' button contrast')}
console.log('Themes: six palettes, account isolation, first-paint cache, logout reset, validated names and readable body/button contrast passed');
