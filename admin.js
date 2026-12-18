const API_BASE = "https://YOUR-RENDER-SERVICE.onrender.com";
const $ = s => document.querySelector(s);
let token = "";
function status(el, message, error=false){el.textContent=message;el.style.color=error?"#b42318":"#17814c";}
async function api(path, options={}) {
  const headers = {...(options.headers||{})};
  if(token) headers.Authorization = `Bearer ${token}`;
  if(options.body && !(options.body instanceof FormData)) headers["Content-Type"]="application/json";
  const response = await fetch(API_BASE+path,{...options,headers});
  const data = await response.json().catch(()=>({detail:"Unexpected server response"}));
  if(!response.ok) throw new Error(data.detail||`Request failed (${response.status})`);
  return data;
}
$("#loginBtn").onclick=async()=>{
  try{
    const result=await fetch(API_BASE+"/api/admin/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password:$("#password").value})});
    const data=await result.json(); if(!result.ok) throw new Error(data.detail||"Login failed");
    token=data.token; $("#loginCard").classList.add("hidden"); $("#manager").classList.remove("hidden"); await load();
  }catch(e){status($("#loginStatus"),e.message,true);}
};
async function load(){
  try{const data=await api("/api/admin/"+$("#collection").value);$("#jsonEditor").value=JSON.stringify(data,null,2);status($("#managerStatus"),"Latest data loaded from GitHub.");}
  catch(e){status($("#managerStatus"),e.message,true);}
}
$("#loadBtn").onclick=load;
$("#collection").onchange=load;
$("#saveBtn").onclick=async()=>{
  try{const value=JSON.parse($("#jsonEditor").value);if(!Array.isArray(value)||!value.every(x=>x&&typeof x==="object"&&!Array.isArray(x)))throw new Error("Enter a JSON array containing objects.");
    const result=await api("/api/admin/"+$("#collection").value,{method:"PUT",body:JSON.stringify(value)});
    status($("#managerStatus"),`${result.message} ${result.count} items committed to GitHub.`);
  }catch(e){status($("#managerStatus"),e.message,true);}
};
$("#uploadBtn").onclick=async()=>{
  const file=$("#uploadFile").files[0];if(!file){status($("#managerStatus"),"Choose a file first.",true);return;}
  const form=new FormData();form.append("file",file);
  try{const result=await api("/api/admin/upload",{method:"POST",body:form});$("#uploadResult").textContent=JSON.stringify(result.file,null,2);status($("#managerStatus"),"Upload committed at repository root.");}
  catch(e){status($("#managerStatus"),e.message,true);}
};
