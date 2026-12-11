var N=globalThis,D=N.ShadowRoot&&(N.ShadyCSS===void 0||N.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,B=Symbol(),nt=new WeakMap,T=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==B)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(D&&t===void 0){let s=e!==void 0&&e.length===1;s&&(t=nt.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&nt.set(e,t))}return t}toString(){return this.cssText}},at=i=>new T(typeof i=="string"?i:i+"",void 0,B),W=(i,...t)=>{let e=i.length===1?i[0]:t.reduce((s,r,o)=>s+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+i[o+1],i[0]);return new T(e,i,B)},lt=(i,t)=>{if(D)i.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let s=document.createElement("style"),r=N.litNonce;r!==void 0&&s.setAttribute("nonce",r),s.textContent=e.cssText,i.appendChild(s)}},F=D?i=>i:i=>i instanceof CSSStyleSheet?(t=>{let e="";for(let s of t.cssRules)e+=s.cssText;return at(e)})(i):i;var{is:Ct,defineProperty:Tt,getOwnPropertyDescriptor:kt,getOwnPropertyNames:Rt,getOwnPropertySymbols:Pt,getPrototypeOf:Mt}=Object,V=globalThis,ct=V.trustedTypes,Ht=ct?ct.emptyScript:"",Ut=V.reactiveElementPolyfillSupport,k=(i,t)=>i,q={toAttribute(i,t){switch(t){case Boolean:i=i?Ht:null;break;case Object:case Array:i=i==null?i:JSON.stringify(i)}return i},fromAttribute(i,t){let e=i;switch(t){case Boolean:e=i!==null;break;case Number:e=i===null?null:Number(i);break;case Object:case Array:try{e=JSON.parse(i)}catch{e=null}}return e}},dt=(i,t)=>!Ct(i,t),ht={attribute:!0,type:String,converter:q,reflect:!1,useDefault:!1,hasChanged:dt};Symbol.metadata??=Symbol("metadata"),V.litPropertyMetadata??=new WeakMap;var g=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=ht){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let s=Symbol(),r=this.getPropertyDescriptor(t,s,e);r!==void 0&&Tt(this.prototype,t,r)}}static getPropertyDescriptor(t,e,s){let{get:r,set:o}=kt(this.prototype,t)??{get(){return this[e]},set(n){this[e]=n}};return{get:r,set(n){let p=r?.call(this);o?.call(this,n),this.requestUpdate(t,p,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??ht}static _$Ei(){if(this.hasOwnProperty(k("elementProperties")))return;let t=Mt(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(k("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(k("properties"))){let e=this.properties,s=[...Rt(e),...Pt(e)];for(let r of s)this.createProperty(r,e[r])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[s,r]of e)this.elementProperties.set(s,r)}this._$Eh=new Map;for(let[e,s]of this.elementProperties){let r=this._$Eu(e,s);r!==void 0&&this._$Eh.set(r,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let s=new Set(t.flat(1/0).reverse());for(let r of s)e.unshift(F(r))}else t!==void 0&&e.push(F(t));return e}static _$Eu(t,e){let s=e.attribute;return s===!1?void 0:typeof s=="string"?s:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return lt(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){let s=this.constructor.elementProperties.get(t),r=this.constructor._$Eu(t,s);if(r!==void 0&&s.reflect===!0){let o=(s.converter?.toAttribute!==void 0?s.converter:q).toAttribute(e,s.type);this._$Em=t,o==null?this.removeAttribute(r):this.setAttribute(r,o),this._$Em=null}}_$AK(t,e){let s=this.constructor,r=s._$Eh.get(t);if(r!==void 0&&this._$Em!==r){let o=s.getPropertyOptions(r),n=typeof o.converter=="function"?{fromAttribute:o.converter}:o.converter?.fromAttribute!==void 0?o.converter:q;this._$Em=r;let p=n.fromAttribute(e,o.type);this[r]=p??this._$Ej?.get(r)??p,this._$Em=null}}requestUpdate(t,e,s,r=!1,o){if(t!==void 0){let n=this.constructor;if(r===!1&&(o=this[t]),s??=n.getPropertyOptions(t),!((s.hasChanged??dt)(o,e)||s.useDefault&&s.reflect&&o===this._$Ej?.get(t)&&!this.hasAttribute(n._$Eu(t,s))))return;this.C(t,e,s)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:r,wrapped:o},n){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,n??e??this[t]),o!==!0||n!==void 0)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),r===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,o]of this._$Ep)this[r]=o;this._$Ep=void 0}let s=this.constructor.elementProperties;if(s.size>0)for(let[r,o]of s){let{wrapped:n}=o,p=this[r];n!==!0||this._$AL.has(r)||p===void 0||this.C(r,void 0,o,p)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(s=>s.hostUpdate?.()),this.update(e)):this._$EM()}catch(s){throw t=!1,this._$EM(),s}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};g.elementStyles=[],g.shadowRootOptions={mode:"open"},g[k("elementProperties")]=new Map,g[k("finalized")]=new Map,Ut?.({ReactiveElement:g}),(V.reactiveElementVersions??=[]).push("2.1.2");var X=globalThis,pt=i=>i,j=X.trustedTypes,ut=j?j.createPolicy("lit-html",{createHTML:i=>i}):void 0,yt="$lit$",v=`lit$${Math.random().toFixed(9).slice(2)}$`,bt="?"+v,Ot=`<${bt}>`,A=document,P=()=>A.createComment(""),M=i=>i===null||typeof i!="object"&&typeof i!="function",tt=Array.isArray,Lt=i=>tt(i)||typeof i?.[Symbol.iterator]=="function",K=`[ 	
\f\r]`,R=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,mt=/-->/g,ft=/>/g,b=RegExp(`>|${K}(?:([^\\s"'>=/]+)(${K}*=${K}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),$t=/'/g,gt=/"/g,_t=/^(?:script|style|textarea|title)$/i,et=i=>(t,...e)=>({_$litType$:i,strings:t,values:e}),c=et(1),st=et(2),Kt=et(3),w=Symbol.for("lit-noChange"),h=Symbol.for("lit-nothing"),vt=new WeakMap,_=A.createTreeWalker(A,129);function At(i,t){if(!tt(i)||!i.hasOwnProperty("raw"))throw Error("invalid template strings array");return ut!==void 0?ut.createHTML(t):t}var Nt=(i,t)=>{let e=i.length-1,s=[],r,o=t===2?"<svg>":t===3?"<math>":"",n=R;for(let p=0;p<e;p++){let a=i[p],d,u,l=-1,f=0;for(;f<a.length&&(n.lastIndex=f,u=n.exec(a),u!==null);)f=n.lastIndex,n===R?u[1]==="!--"?n=mt:u[1]!==void 0?n=ft:u[2]!==void 0?(_t.test(u[2])&&(r=RegExp("</"+u[2],"g")),n=b):u[3]!==void 0&&(n=b):n===b?u[0]===">"?(n=r??R,l=-1):u[1]===void 0?l=-2:(l=n.lastIndex-u[2].length,d=u[1],n=u[3]===void 0?b:u[3]==='"'?gt:$t):n===gt||n===$t?n=b:n===mt||n===ft?n=R:(n=b,r=void 0);let m=n===b&&i[p+1].startsWith("/>")?" ":"";o+=n===R?a+Ot:l>=0?(s.push(d),a.slice(0,l)+yt+a.slice(l)+v+m):a+v+(l===-2?p:m)}return[At(i,o+(i[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),s]},H=class i{constructor({strings:t,_$litType$:e},s){let r;this.parts=[];let o=0,n=0,p=t.length-1,a=this.parts,[d,u]=Nt(t,e);if(this.el=i.createElement(d,s),_.currentNode=this.el.content,e===2||e===3){let l=this.el.content.firstChild;l.replaceWith(...l.childNodes)}for(;(r=_.nextNode())!==null&&a.length<p;){if(r.nodeType===1){if(r.hasAttributes())for(let l of r.getAttributeNames())if(l.endsWith(yt)){let f=u[n++],m=r.getAttribute(l).split(v),x=/([.?@])?(.*)/.exec(f);a.push({type:1,index:o,name:x[2],strings:m,ctor:x[1]==="."?G:x[1]==="?"?Y:x[1]==="@"?Z:S}),r.removeAttribute(l)}else l.startsWith(v)&&(a.push({type:6,index:o}),r.removeAttribute(l));if(_t.test(r.tagName)){let l=r.textContent.split(v),f=l.length-1;if(f>0){r.textContent=j?j.emptyScript:"";for(let m=0;m<f;m++)r.append(l[m],P()),_.nextNode(),a.push({type:2,index:++o});r.append(l[f],P())}}}else if(r.nodeType===8)if(r.data===bt)a.push({type:2,index:o});else{let l=-1;for(;(l=r.data.indexOf(v,l+1))!==-1;)a.push({type:7,index:o}),l+=v.length-1}o++}}static createElement(t,e){let s=A.createElement("template");return s.innerHTML=t,s}};function E(i,t,e=i,s){if(t===w)return t;let r=s!==void 0?e._$Co?.[s]:e._$Cl,o=M(t)?void 0:t._$litDirective$;return r?.constructor!==o&&(r?._$AO?.(!1),o===void 0?r=void 0:(r=new o(i),r._$AT(i,e,s)),s!==void 0?(e._$Co??=[])[s]=r:e._$Cl=r),r!==void 0&&(t=E(i,r._$AS(i,t.values),r,s)),t}var J=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:s}=this._$AD,r=(t?.creationScope??A).importNode(e,!0);_.currentNode=r;let o=_.nextNode(),n=0,p=0,a=s[0];for(;a!==void 0;){if(n===a.index){let d;a.type===2?d=new U(o,o.nextSibling,this,t):a.type===1?d=new a.ctor(o,a.name,a.strings,this,t):a.type===6&&(d=new Q(o,this,t)),this._$AV.push(d),a=s[++p]}n!==a?.index&&(o=_.nextNode(),n++)}return _.currentNode=A,r}p(t){let e=0;for(let s of this._$AV)s!==void 0&&(s.strings!==void 0?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}},U=class i{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,r){this.type=2,this._$AH=h,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=E(this,t,e),M(t)?t===h||t==null||t===""?(this._$AH!==h&&this._$AR(),this._$AH=h):t!==this._$AH&&t!==w&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):Lt(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==h&&M(this._$AH)?this._$AA.nextSibling.data=t:this.T(A.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:s}=t,r=typeof s=="number"?this._$AC(t):(s.el===void 0&&(s.el=H.createElement(At(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===r)this._$AH.p(e);else{let o=new J(r,this),n=o.u(this.options);o.p(e),this.T(n),this._$AH=o}}_$AC(t){let e=vt.get(t.strings);return e===void 0&&vt.set(t.strings,e=new H(t)),e}k(t){tt(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,s,r=0;for(let o of t)r===e.length?e.push(s=new i(this.O(P()),this.O(P()),this,this.options)):s=e[r],s._$AI(o),r++;r<e.length&&(this._$AR(s&&s._$AB.nextSibling,r),e.length=r)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let s=pt(t).nextSibling;pt(t).remove(),t=s}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},S=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,r,o){this.type=1,this._$AH=h,this._$AN=void 0,this.element=t,this.name=e,this._$AM=r,this.options=o,s.length>2||s[0]!==""||s[1]!==""?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=h}_$AI(t,e=this,s,r){let o=this.strings,n=!1;if(o===void 0)t=E(this,t,e,0),n=!M(t)||t!==this._$AH&&t!==w,n&&(this._$AH=t);else{let p=t,a,d;for(t=o[0],a=0;a<o.length-1;a++)d=E(this,p[s+a],e,a),d===w&&(d=this._$AH[a]),n||=!M(d)||d!==this._$AH[a],d===h?t=h:t!==h&&(t+=(d??"")+o[a+1]),this._$AH[a]=d}n&&!r&&this.j(t)}j(t){t===h?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},G=class extends S{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===h?void 0:t}},Y=class extends S{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==h)}},Z=class extends S{constructor(t,e,s,r,o){super(t,e,s,r,o),this.type=5}_$AI(t,e=this){if((t=E(this,t,e,0)??h)===w)return;let s=this._$AH,r=t===h&&s!==h||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,o=t!==h&&(s===h||r);r&&this.element.removeEventListener(this.name,this,s),o&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},Q=class{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){E(this,t)}};var Dt=X.litHtmlPolyfillSupport;Dt?.(H,U),(X.litHtmlVersions??=[]).push("3.3.3");var wt=(i,t,e)=>{let s=e?.renderBefore??t,r=s._$litPart$;if(r===void 0){let o=e?.renderBefore??null;s._$litPart$=r=new U(t.insertBefore(P(),o),o,void 0,e??{})}return r._$AI(i),r};var rt=globalThis,y=class extends g{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=wt(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return w}};y._$litElement$=!0,y.finalized=!0,rt.litElementHydrateSupport?.({LitElement:y});var Vt=rt.litElementPolyfillSupport;Vt?.({LitElement:y});(rt.litElementVersions??=[]).push("4.2.2");var $={month:"month",upcoming:"upcoming",recent:"recent",table:"table",chart:"chart",detail:"detail"},St=Object.values($),xt=["#4e79a7","#f28e2b","#59a14f","#e15759","#76b7b2","#edc948","#b07aa1","#9c755f"],it=180,Et=.62,jt=864e5;function z(i){return typeof i=="object"&&i!==null}function zt(i){if(!z(i)||!z(i.tableau))return!1;let t=i.tableau;return Array.isArray(i.a_venir)&&Array.isArray(i.ce_mois)&&Array.isArray(i.dernieres)&&Array.isArray(t.fournisseurs)&&Array.isArray(t.mois)&&z(t.liens)}function It(i){return typeof i=="string"&&St.includes(i)}var ot=class extends y{static{this.properties={hass:{attribute:!1},config:{state:!0}}}setConfig(t){if(!z(t)||typeof t.entity!="string")throw new Error("openpaperless-card : \xAB entity \xBB est obligatoire");if(!It(t.view))throw new Error(`openpaperless-card : \xAB view \xBB doit \xEAtre l'une de ${St.join(", ")}`);if(t.view===$.detail&&typeof t.month!="string")throw new Error("openpaperless-card : la vue \xAB detail \xBB demande \xAB month \xBB");let e={type:String(t.type),entity:t.entity,view:t.view};typeof t.title=="string"&&(e.title=t.title),typeof t.month=="string"&&(e.month=t.month),typeof t.month_path=="string"&&(e.month_path=t.month_path),this.config=e}getCardSize(){return this.config?.view===$.table?8:5}get locale(){return this.hass?.locale?.language??document.documentElement.lang??"fr"}get unit(){let t=this.config&&this.hass?.states[this.config.entity]?.attributes.unit_of_measurement;return typeof t=="string"?t:void 0}money(t){if(t==null)return"";let e=this.unit;return e?new Intl.NumberFormat(this.locale,{style:"currency",currency:e}).format(t):new Intl.NumberFormat(this.locale,{minimumFractionDigits:2,maximumFractionDigits:2}).format(t)}day(t,e=!1){if(!t)return"";let s=e?{day:"2-digit",month:"2-digit",year:"numeric"}:{day:"2-digit",month:"2-digit"};return new Intl.DateTimeFormat(this.locale,s).format(new Date(`${t}T12:00:00`))}color(t,e){let s=e.fournisseurs.indexOf(t);return xt[(s<0?e.fournisseurs.length:s)%xt.length]??"currentColor"}monthHref(t){return this.config?.month_path?`${this.config.month_path}${t}`:void 0}open(t,e){let s=this.monthHref(t);s&&(e?.preventDefault(),history.pushState(null,"",s),window.dispatchEvent(new CustomEvent("location-changed",{detail:{replace:!1}})))}render(){if(!this.config||!this.hass)return h;let t=this.hass.states[this.config.entity],e=t?.attributes,s=t?zt(e)?this.view(e):c`<p class="empty">Données incomplètes : mettre à jour le service OpenPaperless.</p>`:c`<p class="empty">Entité introuvable : ${this.config.entity}</p>`;return c`<ha-card>
      ${this.config.title?c`<h1 class="title">${this.config.title}</h1>`:h}
      <div class="body ${this.config.view}">${s}</div>
    </ha-card>`}view(t){let e=this.config;if(!e)return c``;switch(e.view){case $.month:return this.monthView(t,t.tableau.mois[0]);case $.upcoming:return this.upcomingView(t);case $.recent:return this.rowsView(t.dernieres,t,!0);case $.table:return this.tableView(t);case $.chart:return this.chartView(t);case $.detail:return this.monthView(t,t.tableau.mois.find(s=>s.cle===e.month))}}pdf(t){return t?c`<a class="pdf" href=${t} target="_blank" rel="noopener">PDF</a>`:h}dot(t,e){return c`<span class="dot" style="background:${this.color(t,e.tableau)}"></span>`}monthView(t,e){if(!e)return c`<p class="empty">Ce mois n'est plus dans le tableau.</p>`;let s=e.documents.filter(a=>!a.locatif),r=e.documents.filter(a=>a.locatif),o=Object.entries(e.prevu),n=this.config?.view===$.detail,p=a=>c`<tr>
      <td class="muted">${this.day(a.date)}</td>
      <td class="name">${this.dot(a.fournisseur,t)}${a.fournisseur}</td>
      <td class="num ${(a.montant??0)<0?"credit":""}">${this.money(a.montant)}</td>
      ${n?c`<td class="muted">${a.echeance?`\xE9ch. ${this.day(a.echeance)}`:""}</td>`:h}
      <td class="num">${this.pdf(a.pdf)}</td>
    </tr>`;return c`<div class="scroll">
        <table>
          ${s.map(p)}
          ${o.map(([a,d])=>c`<tr class="expected">
              <td class="muted">≈</td>
              <td class="name">${this.dot(a,t)}${a}</td>
              <td class="num">${this.money(d)}</td>
              ${n?c`<td class="muted">attendue</td>`:h}
              <td></td>
            </tr>`)}
          ${s.length||o.length?h:c`<tr><td class="empty">Aucune dépense.</td></tr>`}
        </table>
        ${r.length?c`<div class="section">Locatif</div>
              <table>
                ${r.map(p)}
              </table>`:h}
      </div>
      <div class="foot">
        <span>Total</span><strong>${this.money(e.total)}</strong>
        ${e.prevision!==null?c`<span class="muted">≈ ${this.money(e.prevision)} prévus</span>`:h}
        ${this.config?.view===$.month?this.moreLink(e):h}
      </div>`}moreLink(t){let e=this.monthHref(t.cle);return e?c`<a class="more" href=${e} @click=${s=>this.open(t.cle,s)}>Tout le mois →</a>`:h}provider(t,e){let s=e.tableau.liens[t];return c`${this.dot(t,e)}${s?c`<a href=${s} target="_blank" rel="noopener">${t}</a>`:t}`}upcomingView(t){if(!t.a_venir.length)return c`<p class="empty">Rien à payer pour l'instant.</p>`;let e=new Date(new Date().toDateString()).getTime();return c`<div class="scroll">
      <table>
        ${t.a_venir.map(s=>{let r=s.echeance?Math.round((new Date(`${s.echeance}T00:00:00`).getTime()-e)/jt):null;return c`<tr>
            <td><span class="badge">${r===null?"":r<=0?"aujourd'hui":`dans ${r} j`}</span></td>
            <td class="name">${this.dot(s.fournisseur,t)}${s.fournisseur}</td>
            <td class="num">${this.money(s.montant)}</td>
            <td class="muted">${this.day(s.echeance)}</td>
            <td class="num">${this.pdf(s.pdf)}</td>
          </tr>`})}
      </table>
    </div>`}rowsView(t,e,s){return c`<div class="scroll">
      <table>
        ${t.map(r=>c`<tr>
            <td class="muted">${this.day(r.date,s)}</td>
            <td class="name">${this.dot(r.fournisseur,e)}${r.fournisseur}</td>
            <td class="num ${(r.montant??0)<0?"credit":""}">${this.money(r.montant)}</td>
            <td class="num">${this.pdf(r.pdf)}</td>
          </tr>`)}
      </table>
    </div>`}cell(t,e){return c`${(t??[]).map(s=>c`<div class=${(s.montant??0)<0?"credit":""}>
          ${s.pdf?c`<a href=${s.pdf} target="_blank" rel="noopener">${this.money(s.montant)}</a>`:this.money(s.montant)}
        </div>`)}${e!==void 0?c`<div class="expected">≈ ${this.money(e)}</div>`:h}`}monthHead(t){let e=this.monthHref(t.cle);return e?c`<a href=${e} @click=${s=>this.open(t.cle,s)}>${t.libelle}</a>`:c`${t.libelle}`}tableView(t){let e=t.tableau;return c`<div class="hscroll">
        <table class="cross">
          <thead>
            <tr>
              <th class="sticky">Fournisseur</th>
              ${e.mois.map(s=>c`<th class="num">${this.monthHead(s)}</th>`)}
            </tr>
          </thead>
          <tbody>
            ${e.fournisseurs.map(s=>c`<tr class="provider" style="--c:${this.color(s,e)}">
                <th class="sticky">${this.provider(s,t)}</th>
                ${e.mois.map(r=>c`<td class="num">${this.cell(r.cellules[s],r.prevu[s])}</td>`)}
              </tr>`)}
          </tbody>
          <tfoot>
            <tr>
              <th class="sticky">Total</th>
              ${e.mois.map(s=>c`<td class="num">
                  <strong>${this.money(s.total)}</strong>
                  ${s.prevision!==null?c`<div class="expected">≈ ${this.money(s.prevision)}</div>`:h}
                </td>`)}
            </tr>
            ${e.locatif?c`<tr class="rental">
                  <th class="sticky">Locatif</th>
                  ${e.mois.map(s=>c`<td class="num">${s.locatif?this.money(s.locatif):""}</td>`)}
                </tr>`:h}
          </tfoot>
        </table>
      </div>
      <div class="foot muted">
        Un fournisseur ouvre son espace client, un mois sa page. ≈ : facture attendue, à son montant habituel.
      </div>`}chartView(t){let e=t.tableau,s=[...e.mois].reverse(),r=l=>(l??[]).reduce((f,m)=>f+(m.montant??0),0),o=s.map(l=>{let f=0,m=0,x=e.fournisseurs.flatMap(C=>{let O=[],L=r(l.cellules[C]);L>0&&O.push({p:C,from:f,to:f+=L,expected:!1}),L<0&&O.push({p:C,from:m,to:m+=L,expected:!1});let I=l.prevu[C];return I!==void 0&&I>0&&O.push({p:C,from:f,to:f+=I,expected:!0}),O});return{m:l,parts:x,up:f,down:m}}),n=Math.max(1,...o.map(l=>l.up)),p=Math.min(0,...o.map(l=>l.down)),a=it/(n-p),d=l=>(n-l)*a,u=100/Math.max(1,s.length);return c`<svg class="bars" viewBox="0 0 100 ${it+14}" preserveAspectRatio="none" role="img">
        <line class="axis" x1="0" x2="100" y1=${d(0)} y2=${d(0)}></line>
        <line class="grid" x1="0" x2="100" y1=${d(n)} y2=${d(n)}></line>
        ${o.map((l,f)=>st`<g class="bar" @click=${()=>this.open(l.m.cle)}>
            <title>${l.m.libelle} : ${this.money(l.m.total)}${l.m.prevision!==null?` (\u2248 ${this.money(l.m.prevision)} pr\xE9vus)`:""}</title>
            <rect class="hit" x=${f*u} y="0" width=${u} height=${it}></rect>
            ${l.parts.map(m=>st`<rect x=${f*u+u*(1-Et)/2} width=${u*Et}
                y=${d(Math.max(m.from,m.to))} height=${Math.abs(m.to-m.from)*a}
                fill=${this.color(m.p,e)} class=${m.expected?"expected":""}></rect>`)}
          </g>`)}
      </svg>
      <div class="scale muted">${this.money(n)}</div>
      <div class="months">${s.map(l=>c`<span>${l.libelle.split(" ")[0]}</span>`)}</div>
      <div class="legend">
        ${e.fournisseurs.map(l=>c`<span>${this.dot(l,t)}${l}</span>`)}
        <span class="muted">clair : attendu</span>
      </div>`}static{this.styles=W`
    :host {
      --op-gap: 8px;
      --op-scroll: 320px;
    }
    ha-card {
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
      flex-shrink: 0;
    }
    td.name {
      white-space: normal;
    }
    .body {
      box-sizing: border-box;
      padding: 8px 16px 16px;
      display: flex;
      flex-direction: column;
      gap: var(--op-gap);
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
    /* Une ligne, un fournisseur : ses montants dans sa couleur (assombrie pour rester lisible),
       le fond légèrement teinté, colonne figée comprise. */
    .cross .provider td,
    .cross .provider th {
      background-color: var(--card-background-color, var(--ha-card-background));
      background-image: linear-gradient(
        color-mix(in srgb, var(--c) 9%, transparent),
        color-mix(in srgb, var(--c) 9%, transparent)
      );
    }
    .cross .provider td,
    .cross .provider td a {
      color: color-mix(in srgb, var(--c) 70%, var(--primary-text-color));
    }
    .cross .provider .expected {
      color: color-mix(in srgb, var(--c) 45%, var(--secondary-text-color));
    }
    .cross .provider th a {
      color: var(--primary-text-color);
    }
    .cross tbody tr + tr td,
    .cross tbody tr + tr th {
      border-top: 2px solid var(--card-background-color, var(--ha-card-background));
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
    svg.bars {
      width: 100%;
      height: 200px;
    }
    svg.bars .axis {
      stroke: var(--divider-color);
      stroke-width: 0.3;
    }
    svg.bars .hit {
      fill: transparent;
    }
    svg.bars .bar {
      cursor: pointer;
    }
    svg.bars .bar:hover .hit {
      fill: var(--secondary-background-color);
    }
    svg.bars rect.expected {
      opacity: 0.35;
    }
    svg.bars .grid {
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
  `}};customElements.get("openpaperless-card")||customElements.define("openpaperless-card",ot);window.customCards??=[];window.customCards.some(i=>i.type==="openpaperless-card")||window.customCards.push({type:"openpaperless-card",name:"OpenPaperless : factures",description:"D\xE9penses du mois, \xE0 payer, tableau crois\xE9 et graphique par fournisseur."});export{ot as OpenPaperlessCard,$ as VIEW};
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
