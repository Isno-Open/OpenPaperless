var N=globalThis,D=N.ShadowRoot&&(N.ShadyCSS===void 0||N.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,B=Symbol(),ot=new WeakMap,T=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==B)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(D&&t===void 0){let s=e!==void 0&&e.length===1;s&&(t=ot.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&ot.set(e,t))}return t}toString(){return this.cssText}},at=r=>new T(typeof r=="string"?r:r+"",void 0,B),W=(r,...t)=>{let e=r.length===1?r[0]:t.reduce((s,i,n)=>s+(o=>{if(o._$cssResult$===!0)return o.cssText;if(typeof o=="number")return o;throw Error("Value passed to 'css' function must be a 'css' function result: "+o+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(i)+r[n+1],r[0]);return new T(e,r,B)},lt=(r,t)=>{if(D)r.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let s=document.createElement("style"),i=N.litNonce;i!==void 0&&s.setAttribute("nonce",i),s.textContent=e.cssText,r.appendChild(s)}},F=D?r=>r:r=>r instanceof CSSStyleSheet?(t=>{let e="";for(let s of t.cssRules)e+=s.cssText;return at(e)})(r):r;var{is:Ct,defineProperty:Tt,getOwnPropertyDescriptor:Rt,getOwnPropertyNames:Pt,getOwnPropertySymbols:kt,getPrototypeOf:Mt}=Object,V=globalThis,ht=V.trustedTypes,Ht=ht?ht.emptyScript:"",Ot=V.reactiveElementPolyfillSupport,R=(r,t)=>r,q={toAttribute(r,t){switch(t){case Boolean:r=r?Ht:null;break;case Object:case Array:r=r==null?r:JSON.stringify(r)}return r},fromAttribute(r,t){let e=r;switch(t){case Boolean:e=r!==null;break;case Number:e=r===null?null:Number(r);break;case Object:case Array:try{e=JSON.parse(r)}catch{e=null}}return e}},dt=(r,t)=>!Ct(r,t),ct={attribute:!0,type:String,converter:q,reflect:!1,useDefault:!1,hasChanged:dt};Symbol.metadata??=Symbol("metadata"),V.litPropertyMetadata??=new WeakMap;var g=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=ct){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let s=Symbol(),i=this.getPropertyDescriptor(t,s,e);i!==void 0&&Tt(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){let{get:i,set:n}=Rt(this.prototype,t)??{get(){return this[e]},set(o){this[e]=o}};return{get:i,set(o){let p=i?.call(this);n?.call(this,o),this.requestUpdate(t,p,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??ct}static _$Ei(){if(this.hasOwnProperty(R("elementProperties")))return;let t=Mt(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(R("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(R("properties"))){let e=this.properties,s=[...Pt(e),...kt(e)];for(let i of s)this.createProperty(i,e[i])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[s,i]of e)this.elementProperties.set(s,i)}this._$Eh=new Map;for(let[e,s]of this.elementProperties){let i=this._$Eu(e,s);i!==void 0&&this._$Eh.set(i,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let s=new Set(t.flat(1/0).reverse());for(let i of s)e.unshift(F(i))}else t!==void 0&&e.push(F(t));return e}static _$Eu(t,e){let s=e.attribute;return s===!1?void 0:typeof s=="string"?s:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return lt(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){let s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(i!==void 0&&s.reflect===!0){let n=(s.converter?.toAttribute!==void 0?s.converter:q).toAttribute(e,s.type);this._$Em=t,n==null?this.removeAttribute(i):this.setAttribute(i,n),this._$Em=null}}_$AK(t,e){let s=this.constructor,i=s._$Eh.get(t);if(i!==void 0&&this._$Em!==i){let n=s.getPropertyOptions(i),o=typeof n.converter=="function"?{fromAttribute:n.converter}:n.converter?.fromAttribute!==void 0?n.converter:q;this._$Em=i;let p=o.fromAttribute(e,n.type);this[i]=p??this._$Ej?.get(i)??p,this._$Em=null}}requestUpdate(t,e,s,i=!1,n){if(t!==void 0){let o=this.constructor;if(i===!1&&(n=this[t]),s??=o.getPropertyOptions(t),!((s.hasChanged??dt)(n,e)||s.useDefault&&s.reflect&&n===this._$Ej?.get(t)&&!this.hasAttribute(o._$Eu(t,s))))return;this.C(t,e,s)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:n},o){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,o??e??this[t]),n!==!0||o!==void 0)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),i===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[i,n]of this._$Ep)this[i]=n;this._$Ep=void 0}let s=this.constructor.elementProperties;if(s.size>0)for(let[i,n]of s){let{wrapped:o}=n,p=this[i];o!==!0||this._$AL.has(i)||p===void 0||this.C(i,void 0,n,p)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(s=>s.hostUpdate?.()),this.update(e)):this._$EM()}catch(s){throw t=!1,this._$EM(),s}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};g.elementStyles=[],g.shadowRootOptions={mode:"open"},g[R("elementProperties")]=new Map,g[R("finalized")]=new Map,Ot?.({ReactiveElement:g}),(V.reactiveElementVersions??=[]).push("2.1.2");var X=globalThis,pt=r=>r,j=X.trustedTypes,ut=j?j.createPolicy("lit-html",{createHTML:r=>r}):void 0,vt="$lit$",y=`lit$${Math.random().toFixed(9).slice(2)}$`,_t="?"+y,Ut=`<${_t}>`,A=document,k=()=>A.createComment(""),M=r=>r===null||typeof r!="object"&&typeof r!="function",tt=Array.isArray,Lt=r=>tt(r)||typeof r?.[Symbol.iterator]=="function",K=`[ 	
\f\r]`,P=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,mt=/-->/g,ft=/>/g,_=RegExp(`>|${K}(?:([^\\s"'>=/]+)(${K}*=${K}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),$t=/'/g,gt=/"/g,bt=/^(?:script|style|textarea|title)$/i,et=r=>(t,...e)=>({_$litType$:r,strings:t,values:e}),h=et(1),st=et(2),Kt=et(3),w=Symbol.for("lit-noChange"),c=Symbol.for("lit-nothing"),yt=new WeakMap,b=A.createTreeWalker(A,129);function At(r,t){if(!tt(r)||!r.hasOwnProperty("raw"))throw Error("invalid template strings array");return ut!==void 0?ut.createHTML(t):t}var Nt=(r,t)=>{let e=r.length-1,s=[],i,n=t===2?"<svg>":t===3?"<math>":"",o=P;for(let p=0;p<e;p++){let a=r[p],d,u,l=-1,f=0;for(;f<a.length&&(o.lastIndex=f,u=o.exec(a),u!==null);)f=o.lastIndex,o===P?u[1]==="!--"?o=mt:u[1]!==void 0?o=ft:u[2]!==void 0?(bt.test(u[2])&&(i=RegExp("</"+u[2],"g")),o=_):u[3]!==void 0&&(o=_):o===_?u[0]===">"?(o=i??P,l=-1):u[1]===void 0?l=-2:(l=o.lastIndex-u[2].length,d=u[1],o=u[3]===void 0?_:u[3]==='"'?gt:$t):o===gt||o===$t?o=_:o===mt||o===ft?o=P:(o=_,i=void 0);let m=o===_&&r[p+1].startsWith("/>")?" ":"";n+=o===P?a+Ut:l>=0?(s.push(d),a.slice(0,l)+vt+a.slice(l)+y+m):a+y+(l===-2?p:m)}return[At(r,n+(r[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),s]},H=class r{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let n=0,o=0,p=t.length-1,a=this.parts,[d,u]=Nt(t,e);if(this.el=r.createElement(d,s),b.currentNode=this.el.content,e===2||e===3){let l=this.el.content.firstChild;l.replaceWith(...l.childNodes)}for(;(i=b.nextNode())!==null&&a.length<p;){if(i.nodeType===1){if(i.hasAttributes())for(let l of i.getAttributeNames())if(l.endsWith(vt)){let f=u[o++],m=i.getAttribute(l).split(y),x=/([.?@])?(.*)/.exec(f);a.push({type:1,index:n,name:x[2],strings:m,ctor:x[1]==="."?G:x[1]==="?"?Y:x[1]==="@"?Z:S}),i.removeAttribute(l)}else l.startsWith(y)&&(a.push({type:6,index:n}),i.removeAttribute(l));if(bt.test(i.tagName)){let l=i.textContent.split(y),f=l.length-1;if(f>0){i.textContent=j?j.emptyScript:"";for(let m=0;m<f;m++)i.append(l[m],k()),b.nextNode(),a.push({type:2,index:++n});i.append(l[f],k())}}}else if(i.nodeType===8)if(i.data===_t)a.push({type:2,index:n});else{let l=-1;for(;(l=i.data.indexOf(y,l+1))!==-1;)a.push({type:7,index:n}),l+=y.length-1}n++}}static createElement(t,e){let s=A.createElement("template");return s.innerHTML=t,s}};function E(r,t,e=r,s){if(t===w)return t;let i=s!==void 0?e._$Co?.[s]:e._$Cl,n=M(t)?void 0:t._$litDirective$;return i?.constructor!==n&&(i?._$AO?.(!1),n===void 0?i=void 0:(i=new n(r),i._$AT(r,e,s)),s!==void 0?(e._$Co??=[])[s]=i:e._$Cl=i),i!==void 0&&(t=E(r,i._$AS(r,t.values),i,s)),t}var J=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??A).importNode(e,!0);b.currentNode=i;let n=b.nextNode(),o=0,p=0,a=s[0];for(;a!==void 0;){if(o===a.index){let d;a.type===2?d=new O(n,n.nextSibling,this,t):a.type===1?d=new a.ctor(n,a.name,a.strings,this,t):a.type===6&&(d=new Q(n,this,t)),this._$AV.push(d),a=s[++p]}o!==a?.index&&(n=b.nextNode(),o++)}return b.currentNode=A,i}p(t){let e=0;for(let s of this._$AV)s!==void 0&&(s.strings!==void 0?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}},O=class r{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=c,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=E(this,t,e),M(t)?t===c||t==null||t===""?(this._$AH!==c&&this._$AR(),this._$AH=c):t!==this._$AH&&t!==w&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):Lt(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==c&&M(this._$AH)?this._$AA.nextSibling.data=t:this.T(A.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:s}=t,i=typeof s=="number"?this._$AC(t):(s.el===void 0&&(s.el=H.createElement(At(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{let n=new J(i,this),o=n.u(this.options);n.p(e),this.T(o),this._$AH=n}}_$AC(t){let e=yt.get(t.strings);return e===void 0&&yt.set(t.strings,e=new H(t)),e}k(t){tt(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,s,i=0;for(let n of t)i===e.length?e.push(s=new r(this.O(k()),this.O(k()),this,this.options)):s=e[i],s._$AI(n),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let s=pt(t).nextSibling;pt(t).remove(),t=s}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},S=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,n){this.type=1,this._$AH=c,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=n,s.length>2||s[0]!==""||s[1]!==""?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=c}_$AI(t,e=this,s,i){let n=this.strings,o=!1;if(n===void 0)t=E(this,t,e,0),o=!M(t)||t!==this._$AH&&t!==w,o&&(this._$AH=t);else{let p=t,a,d;for(t=n[0],a=0;a<n.length-1;a++)d=E(this,p[s+a],e,a),d===w&&(d=this._$AH[a]),o||=!M(d)||d!==this._$AH[a],d===c?t=c:t!==c&&(t+=(d??"")+n[a+1]),this._$AH[a]=d}o&&!i&&this.j(t)}j(t){t===c?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},G=class extends S{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===c?void 0:t}},Y=class extends S{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==c)}},Z=class extends S{constructor(t,e,s,i,n){super(t,e,s,i,n),this.type=5}_$AI(t,e=this){if((t=E(this,t,e,0)??c)===w)return;let s=this._$AH,i=t===c&&s!==c||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,n=t!==c&&(s===c||i);i&&this.element.removeEventListener(this.name,this,s),n&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},Q=class{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){E(this,t)}};var Dt=X.litHtmlPolyfillSupport;Dt?.(H,O),(X.litHtmlVersions??=[]).push("3.3.3");var wt=(r,t,e)=>{let s=e?.renderBefore??t,i=s._$litPart$;if(i===void 0){let n=e?.renderBefore??null;s._$litPart$=i=new O(t.insertBefore(k(),n),n,void 0,e??{})}return i._$AI(r),i};var it=globalThis,v=class extends g{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=wt(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return w}};v._$litElement$=!0,v.finalized=!0,it.litElementHydrateSupport?.({LitElement:v});var Vt=it.litElementPolyfillSupport;Vt?.({LitElement:v});(it.litElementVersions??=[]).push("4.2.2");var $={month:"month",upcoming:"upcoming",recent:"recent",table:"table",chart:"chart",detail:"detail"},St=Object.values($),xt=["#4e79a7","#f28e2b","#59a14f","#e15759","#76b7b2","#edc948","#b07aa1","#9c755f"],rt=180,Et=.62,jt=864e5;function z(r){return typeof r=="object"&&r!==null}function zt(r){if(!z(r)||!z(r.tableau))return!1;let t=r.tableau;return Array.isArray(r.a_venir)&&Array.isArray(r.ce_mois)&&Array.isArray(r.dernieres)&&Array.isArray(t.fournisseurs)&&Array.isArray(t.mois)&&z(t.liens)}function It(r){return typeof r=="string"&&St.includes(r)}var nt=class extends v{static{this.properties={hass:{attribute:!1},config:{state:!0}}}setConfig(t){if(!z(t)||typeof t.entity!="string")throw new Error("openpaperless-card : \xAB entity \xBB est obligatoire");if(!It(t.view))throw new Error(`openpaperless-card : \xAB view \xBB doit \xEAtre l'une de ${St.join(", ")}`);if(t.view===$.detail&&typeof t.month!="string")throw new Error("openpaperless-card : la vue \xAB detail \xBB demande \xAB month \xBB");let e={type:String(t.type),entity:t.entity,view:t.view};typeof t.title=="string"&&(e.title=t.title),typeof t.month=="string"&&(e.month=t.month),typeof t.month_path=="string"&&(e.month_path=t.month_path),this.config=e}getCardSize(){return this.config?.view===$.table?8:5}get locale(){return this.hass?.locale?.language??document.documentElement.lang??"fr"}get unit(){let t=this.config&&this.hass?.states[this.config.entity]?.attributes.unit_of_measurement;return typeof t=="string"?t:void 0}money(t){if(t==null)return"";let e=this.unit;return e?new Intl.NumberFormat(this.locale,{style:"currency",currency:e}).format(t):new Intl.NumberFormat(this.locale,{minimumFractionDigits:2,maximumFractionDigits:2}).format(t)}day(t,e=!1){if(!t)return"";let s=e?{day:"2-digit",month:"2-digit",year:"numeric"}:{day:"2-digit",month:"2-digit"};return new Intl.DateTimeFormat(this.locale,s).format(new Date(`${t}T12:00:00`))}color(t,e){let s=e.fournisseurs.indexOf(t);return xt[(s<0?e.fournisseurs.length:s)%xt.length]??"currentColor"}monthHref(t){return this.config?.month_path?`${this.config.month_path}${t}`:void 0}open(t,e){let s=this.monthHref(t);s&&(e?.preventDefault(),history.pushState(null,"",s),window.dispatchEvent(new CustomEvent("location-changed",{detail:{replace:!1}})))}render(){if(!this.config||!this.hass)return c;let t=this.hass.states[this.config.entity],e=t?.attributes,s=t?zt(e)?this.view(e):h`<p class="empty">Données incomplètes : mettre à jour le service OpenPaperless.</p>`:h`<p class="empty">Entité introuvable : ${this.config.entity}</p>`;return h`<ha-card>
      ${this.config.title?h`<h1 class="title">${this.config.title}</h1>`:c}
      <div class="body ${this.config.view}">${s}</div>
    </ha-card>`}view(t){let e=this.config;if(!e)return h``;switch(e.view){case $.month:return this.monthView(t,t.tableau.mois[0]);case $.upcoming:return this.upcomingView(t);case $.recent:return this.rowsView(t.dernieres,t,!0);case $.table:return this.tableView(t);case $.chart:return this.chartView(t);case $.detail:return this.monthView(t,t.tableau.mois.find(s=>s.cle===e.month))}}pdf(t){return t?h`<a class="pdf" href=${t} target="_blank" rel="noopener">PDF</a>`:c}dot(t,e){return h`<span class="dot" style="background:${this.color(t,e.tableau)}"></span>`}monthView(t,e){if(!e)return h`<p class="empty">Ce mois n'est plus dans le tableau.</p>`;let s=e.documents.filter(a=>!a.locatif),i=e.documents.filter(a=>a.locatif),n=Object.entries(e.prevu),o=this.config?.view===$.detail,p=a=>h`<tr>
      <td class="muted">${this.day(a.date)}</td>
      <td class="name">${this.dot(a.fournisseur,t)}${a.fournisseur}</td>
      <td class="num ${(a.montant??0)<0?"credit":""}">${this.money(a.montant)}</td>
      ${o?h`<td class="muted">${a.echeance?`\xE9ch. ${this.day(a.echeance)}`:""}</td>`:c}
      <td class="num">${this.pdf(a.pdf)}</td>
    </tr>`;return h`<div class="scroll">
        <table>
          ${s.map(p)}
          ${n.map(([a,d])=>h`<tr class="expected">
              <td class="muted">≈</td>
              <td class="name">${this.dot(a,t)}${a}</td>
              <td class="num">${this.money(d)}</td>
              ${o?h`<td class="muted">attendue</td>`:c}
              <td></td>
            </tr>`)}
          ${s.length||n.length?c:h`<tr><td class="empty">Aucune dépense.</td></tr>`}
        </table>
        ${i.length?h`<div class="section">Locatif</div>
              <table>
                ${i.map(p)}
              </table>`:c}
      </div>
      <div class="foot">
        <span>Total</span><strong>${this.money(e.total)}</strong>
        ${e.prevision!==null?h`<span class="muted">≈ ${this.money(e.prevision)} prévus</span>`:c}
        ${this.config?.view===$.month?this.moreLink(e):c}
      </div>`}moreLink(t){let e=this.monthHref(t.cle);return e?h`<a class="more" href=${e} @click=${s=>this.open(t.cle,s)}>Tout le mois →</a>`:c}provider(t,e){let s=e.tableau.liens[t];return h`${this.dot(t,e)}${s?h`<a href=${s} target="_blank" rel="noopener">${t}</a>`:t}`}upcomingView(t){if(!t.a_venir.length)return h`<p class="empty">Rien à payer pour l'instant.</p>`;let e=new Date(new Date().toDateString()).getTime();return h`<div class="scroll">
      <table>
        ${t.a_venir.map(s=>{let i=s.echeance?Math.round((new Date(`${s.echeance}T00:00:00`).getTime()-e)/jt):null;return h`<tr>
            <td><span class="badge">${i===null?"":i<=0?"aujourd'hui":`dans ${i} j`}</span></td>
            <td class="name">${this.dot(s.fournisseur,t)}${s.fournisseur}</td>
            <td class="num">${this.money(s.montant)}</td>
            <td class="muted">${this.day(s.echeance)}</td>
            <td class="num">${this.pdf(s.pdf)}</td>
          </tr>`})}
      </table>
    </div>`}rowsView(t,e,s){return h`<div class="scroll">
      <table>
        ${t.map(i=>h`<tr>
            <td class="muted">${this.day(i.date,s)}</td>
            <td class="name">${this.dot(i.fournisseur,e)}${i.fournisseur}</td>
            <td class="num ${(i.montant??0)<0?"credit":""}">${this.money(i.montant)}</td>
            <td class="num">${this.pdf(i.pdf)}</td>
          </tr>`)}
      </table>
    </div>`}cell(t,e){return h`${(t??[]).map(s=>h`<div class=${(s.montant??0)<0?"credit":""}>
          ${s.pdf?h`<a href=${s.pdf} target="_blank" rel="noopener">${this.money(s.montant)}</a>`:this.money(s.montant)}
        </div>`)}${e!==void 0?h`<div class="expected">≈ ${this.money(e)}</div>`:c}`}monthHead(t){let e=this.monthHref(t.cle);return e?h`<a href=${e} @click=${s=>this.open(t.cle,s)}>${t.libelle}</a>`:h`${t.libelle}`}tableView(t){let e=t.tableau;return h`<div class="hscroll">
        <table class="cross">
          <thead>
            <tr>
              <th class="sticky">Fournisseur</th>
              ${e.mois.map(s=>h`<th class="num">${this.monthHead(s)}</th>`)}
            </tr>
          </thead>
          <tbody>
            ${e.fournisseurs.map(s=>h`<tr>
                <th class="sticky">${this.provider(s,t)}</th>
                ${e.mois.map(i=>h`<td class="num">${this.cell(i.cellules[s],i.prevu[s])}</td>`)}
              </tr>`)}
          </tbody>
          <tfoot>
            <tr>
              <th class="sticky">Total</th>
              ${e.mois.map(s=>h`<td class="num">
                  <strong>${this.money(s.total)}</strong>
                  ${s.prevision!==null?h`<div class="expected">≈ ${this.money(s.prevision)}</div>`:c}
                </td>`)}
            </tr>
            ${e.locatif?h`<tr class="rental">
                  <th class="sticky">Locatif</th>
                  ${e.mois.map(s=>h`<td class="num">${s.locatif?this.money(s.locatif):""}</td>`)}
                </tr>`:c}
          </tfoot>
        </table>
      </div>
      <div class="foot muted">
        Un fournisseur ouvre son espace client, un mois sa page. ≈ : facture attendue, à son montant habituel.
      </div>`}chartView(t){let e=t.tableau,s=[...e.mois].reverse(),i=l=>(l??[]).reduce((f,m)=>f+(m.montant??0),0),n=s.map(l=>{let f=0,m=0,x=e.fournisseurs.flatMap(C=>{let U=[],L=i(l.cellules[C]);L>0&&U.push({p:C,from:f,to:f+=L,expected:!1}),L<0&&U.push({p:C,from:m,to:m+=L,expected:!1});let I=l.prevu[C];return I!==void 0&&I>0&&U.push({p:C,from:f,to:f+=I,expected:!0}),U});return{m:l,parts:x,up:f,down:m}}),o=Math.max(1,...n.map(l=>l.up)),p=Math.min(0,...n.map(l=>l.down)),a=rt/(o-p),d=l=>(o-l)*a,u=100/Math.max(1,s.length);return h`<svg class="chart" viewBox="0 0 100 ${rt+14}" preserveAspectRatio="none" role="img">
        <line class="axis" x1="0" x2="100" y1=${d(0)} y2=${d(0)}></line>
        <line class="grid" x1="0" x2="100" y1=${d(o)} y2=${d(o)}></line>
        ${n.map((l,f)=>st`<g class="bar" @click=${()=>this.open(l.m.cle)}>
            <title>${l.m.libelle} : ${this.money(l.m.total)}${l.m.prevision!==null?` (\u2248 ${this.money(l.m.prevision)} pr\xE9vus)`:""}</title>
            <rect class="hit" x=${f*u} y="0" width=${u} height=${rt}></rect>
            ${l.parts.map(m=>st`<rect x=${f*u+u*(1-Et)/2} width=${u*Et}
                y=${d(Math.max(m.from,m.to))} height=${Math.abs(m.to-m.from)*a}
                fill=${this.color(m.p,e)} class=${m.expected?"expected":""}></rect>`)}
          </g>`)}
      </svg>
      <div class="scale muted">${this.money(o)}</div>
      <div class="months">${s.map(l=>h`<span>${l.libelle.split(" ")[0]}</span>`)}</div>
      <div class="legend">
        ${e.fournisseurs.map(l=>h`<span>${this.dot(l,t)}${l}</span>`)}
        <span class="muted">clair : attendu</span>
      </div>`}static{this.styles=W`
    :host {
      --op-gap: 8px;
      --op-scroll: 320px;
    }
    ha-card {
      height: 100%;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .title {
      margin: 0;
      padding: 16px 16px 4px;
      font-size: var(--ha-card-header-font-size, 22px);
      font-weight: 400;
      color: var(--ha-card-header-color, var(--primary-text-color));
    }
    .body > * {
      min-width: 0;
    }
    td.name {
      white-space: normal;
    }
    .body {
      padding: 8px 16px 16px;
      display: flex;
      flex-direction: column;
      gap: var(--op-gap);
      min-height: 0;
    }
    .scroll {
      max-height: var(--op-scroll);
      overflow-y: auto;
    }
    .detail .scroll {
      max-height: none;
    }
    .hscroll {
      overflow-x: auto;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-variant-numeric: tabular-nums;
    }
    td,
    th {
      padding: 6px 8px;
      border-bottom: 1px solid var(--divider-color);
      text-align: left;
      vertical-align: top;
      white-space: nowrap;
    }
    th {
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .num {
      text-align: right;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .credit {
      color: var(--success-color, #43a047);
    }
    .expected {
      color: var(--secondary-text-color);
      font-style: italic;
    }
    a {
      color: var(--primary-color);
      text-decoration: none;
    }
    a:hover {
      text-decoration: underline;
    }
    .pdf {
      font-size: 0.85em;
      font-weight: 500;
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      margin-right: 6px;
      vertical-align: middle;
    }
    .badge {
      font-size: 0.8em;
      padding: 2px 6px;
      border-radius: 10px;
      background: var(--secondary-background-color);
      color: var(--secondary-text-color);
    }
    .section {
      margin-top: 12px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .foot {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 12px;
      padding-top: 4px;
    }
    .foot .more {
      margin-left: auto;
    }
    .empty {
      color: var(--secondary-text-color);
      margin: 0;
    }
    .cross .sticky {
      position: sticky;
      left: 0;
      background: var(--card-background-color, var(--ha-card-background));
      z-index: 1;
      color: var(--primary-text-color);
    }
    .cross tfoot th,
    .cross tfoot td {
      border-bottom: none;
      border-top: 2px solid var(--divider-color);
    }
    .cross tfoot .rental td,
    .cross tfoot .rental th {
      border-top: 1px solid var(--divider-color);
      color: var(--secondary-text-color);
    }
    .chart {
      width: 100%;
      height: 200px;
    }
    .chart .axis {
      stroke: var(--divider-color);
      stroke-width: 0.3;
    }
    .chart .hit {
      fill: transparent;
    }
    .chart .bar {
      cursor: pointer;
    }
    .chart .bar:hover .hit {
      fill: var(--secondary-background-color);
    }
    .chart rect.expected {
      opacity: 0.35;
    }
    .chart .grid {
      stroke: var(--divider-color);
      stroke-width: 0.2;
      stroke-dasharray: 1 1;
    }
    .scale {
      order: -1;
      font-size: 0.8em;
    }
    .months {
      overflow: hidden;
      display: flex;
      color: var(--secondary-text-color);
      font-size: 0.8em;
    }
    .months span {
      flex: 1;
      min-width: 0;
      overflow: hidden;
      text-align: center;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 12px;
      font-size: 0.85em;
    }
  `}};customElements.get("openpaperless-card")||customElements.define("openpaperless-card",nt);window.customCards??=[];window.customCards.some(r=>r.type==="openpaperless-card")||window.customCards.push({type:"openpaperless-card",name:"OpenPaperless : factures",description:"D\xE9penses du mois, \xE0 payer, tableau crois\xE9 et graphique par fournisseur."});export{nt as OpenPaperlessCard,$ as VIEW};
/*! Bundled license information:

@lit/reactive-element/css-tag.js:
  (**
   * @license
   * Copyright 2019 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/reactive-element.js:
lit-html/lit-html.js:
lit-element/lit-element.js:
  (**
   * @license
   * Copyright 2017 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/is-server.js:
  (**
   * @license
   * Copyright 2022 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
