// Set this to the deployed Render API URL (no trailing slash).
const API_BASE = "https://YOUR-RENDER-SERVICE.onrender.com";
const $=s=>document.querySelector(s), safe=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let courses=[], assignments=[], projects=[], questions=[], recommendations=[], contributors=[];
async function api(path, options={}) {
  const headers={...(options.headers||{})};
  if(options.body && !(options.body instanceof FormData)) headers["Content-Type"]="application/json";
  const response=await fetch(API_BASE+path,{...options,headers});
  const data=await response.json().catch(()=>({detail:"Unexpected server response"}));
  if(!response.ok) throw new Error(data.detail||`Request failed (${response.status})`);
  return data;
}
function showError(message){const target=$("#apiNotice");if(target){target.hidden=false;target.textContent=message;}}
function renderCourses(){
  const q=$("#courseSearch").value.toLowerCase();
  const list=courses.filter(c=>(c.name+" "+c.code).toLowerCase().includes(q));
  $("#courseGrid").innerHTML=list.map(c=>`<a class="course-card" href="#course/${encodeURIComponent(c.id)}"><b>${safe(c.code)}</b><h3>${safe(c.name)} →</h3><p>200 Level · First Semester</p></a>`).join("");
  $("#courseEmpty").hidden=!!list.length;
}
function renderQuestions(){
  const q=$("#questionSearch").value.toLowerCase(), f=$("#questionFilter").value;
  const list=questions.filter(x=>(f==="all"||x.course===f)&&(x.title+" "+x.body).toLowerCase().includes(q));
  $("#questionList").innerHTML=list.map(x=>`<article class="question"><b>${safe(x.title)}</b><p>${safe(x.body)}</p><small>${safe(x.course)} · ${safe(x.author||"Anonymous")} · ${safe((x.createdAt||"").slice(0,10))}</small></article>`).join("");
  $("#questionEmpty").hidden=!!list.length;
}
function showCourse(id){
  const c=courses.find(x=>String(x.id)===id); if(!c)return;
  $("#courseDetail")?.remove();
  const el=document.createElement("section");el.id="courseDetail";el.className="panel course-detail";
  el.innerHTML=`<a href="#courses" class="resource">← Back to courses</a><p class="eyebrow">${safe(c.code)} · 200 Level · First Semester</p><h1>${safe(c.name)}</h1><p class="muted">${safe(c.description||c.desc||"")}</p><div class="tabs">${["Overview","Outline","Scheme","Topics","Materials"].map((t,i)=>`<button class="${i===0?"active":""}" data-tab="${t}">${t}</button>`).join("")}</div><div id="courseContent"></div>`;
  $("#courses").after(el);
  function tab(name){
    el.querySelectorAll(".tabs button").forEach(b=>b.classList.toggle("active",b.dataset.tab===name));
    const key={Overview:null,Outline:"outline",Scheme:"scheme",Topics:"topics",Materials:"materials"}[name];
    const values=key?(c[key]||[]):[c.description||c.desc||""];
    $("#courseContent").innerHTML=name==="Topics"?values.map((x,i)=>`<details><summary>${i+1}. ${safe(x)}</summary><p class="muted">Topic notes and learning materials will be added here.</p></details>`).join(""):`<ul class="detail-list">${values.map(x=>`<li>${safe(typeof x==="string"?x:x.title||x.name||JSON.stringify(x))}</li>`).join("")}</ul>`;
  }
  el.querySelectorAll(".tabs button").forEach(b=>b.onclick=()=>tab(b.dataset.tab));tab("Overview");el.scrollIntoView({behavior:"smooth",block:"start"});
}
function route(){const h=location.hash||"#home";if(h.startsWith("#course/"))showCourse(decodeURIComponent(h.split("/")[1]));else $("#courseDetail")?.remove();$("#nav").classList.remove("open");$("#menu").setAttribute("aria-expanded","false");}
function renderAssignments(){
  $("#assignmentList").innerHTML=assignments.map(a=>`<article class="assignment"><b>${safe(a.title)}</b><p>${safe(a.description||a.body||"")}</p><small>${safe(a.course||"")}</small> · <span class="tag ${a.status==="Open"?"open":""}">${safe(a.status||"Available")}</span>${a.fileUrl?`<p><a class="resource" href="${safe(a.fileUrl)}" target="_blank" rel="noopener">Open attachment →</a></p>`:""}</article>`).join("");
}
function renderProjects(){
  $("#projectGrid").innerHTML=projects.map(p=>`<article class="project"><b>${safe(p.title||p.name)}</b><p>${safe(p.description||"")}</p>${p.url?`<a class="resource" href="${safe(p.url)}" target="_blank" rel="noopener">Open →</a>`:""}</article>`).join("");
}
async function boot(){
  try{
    const results=await Promise.all(["courses","assignments","projects","questions","recommendations","contributors"].map(x=>api("/api/"+x)));
    [courses,assignments,projects,questions,recommendations,contributors]=results;
    // This site is intentionally fixed to 200 Level, First Semester.
    courses=courses.filter(c=>(!c.level||c.level==="200 Level")&&(!c.semester||c.semester==="First Semester"));
    assignments=assignments.filter(a=>!a.semester||a.semester==="First Semester");
    renderCourses();renderAssignments();renderProjects();
    const codes=[...new Set(courses.map(c=>c.code).filter(Boolean))];
    $("#questionCourse").innerHTML='<option value="">Choose a course</option>'+codes.map(c=>`<option>${safe(c)}</option>`).join("");
    $("#questionFilter").innerHTML='<option value="all">All courses</option>'+codes.map(c=>`<option>${safe(c)}</option>`).join("");
    renderQuestions();
    // Render recommendations and contributors in the resources panel when supplied.
    const resources=$(".side .panel");
    if(recommendations.length||contributors.length){
      const extra=document.createElement("div");extra.className="panel";
      extra.innerHTML=`${recommendations.length?`<h2>Recommendations</h2>${recommendations.map(x=>`<a class="resource" href="${safe(x.url||"#")}" target="_blank" rel="noopener">${safe(x.title||x.name||"Resource")} →</a>`).join("")}`:""}${contributors.length?`<h2>Contributors</h2>${contributors.map(x=>`<p class="resource">${safe(x.name||x.fullName||"Contributor")}${x.role?" · "+safe(x.role):""}</p>`).join("")}`:""}`;
      resources.after(extra);
    }
  }catch(e){showError("The live content service could not be reached. "+e.message+" Check the API_BASE value and backend deployment.");}
}
$("#courseSearch").oninput=renderCourses;$("#questionSearch").oninput=renderQuestions;$("#questionFilter").onchange=renderQuestions;
$("#questionForm").onsubmit=async e=>{
  e.preventDefault();const d=new FormData(e.target);
  const payload={title:String(d.get("title")).trim(),course:String(d.get("course")),author:String(d.get("author")).trim()||"Anonymous",body:String(d.get("body")).trim()};
  try{await api("/api/questions",{method:"POST",body:JSON.stringify(payload)});questions=await api("/api/questions");e.target.reset();renderQuestions();$("#feedback").textContent="Your question has been shared with the community.";$("#questions").scrollIntoView({behavior:"smooth"});}
  catch(err){$("#feedback").textContent="Question could not be submitted: "+err.message;}
};
$("#menu").onclick=()=>{const open=$("#nav").classList.toggle("open");$("#menu").setAttribute("aria-expanded",String(open));};
window.addEventListener("hashchange",route);$("#year").textContent=new Date().getFullYear();
const notice=document.createElement("p");notice.id="apiNotice";notice.className="empty";notice.hidden=true;document.querySelector("main").prepend(notice);
route();boot();
