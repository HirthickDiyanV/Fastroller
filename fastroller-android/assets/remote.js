// Fastroller Remote. Bundled locally on both endpoints. No network scripts.
"use strict";
const phone = typeof Phone !== "undefined";
const enc = new TextEncoder(), dec = new TextDecoder();
const bytes = n => crypto.getRandomValues(new Uint8Array(n));
const hex = a => Array.from(a, x => x.toString(16).padStart(2,"0")).join("");
const join = (...parts) => {
    const out = new Uint8Array(parts.reduce((n,p)=>n+p.length,0));
    let i=0;
    for(const p of parts){out.set(p,i);i+=p.length;}
    return out;
};
let relay=null;
let local, broker, peer, key, topic, heartbeat, retry, timeout, secret;
let attempt="", connected=false, channels={}, stopped=false, ready=false;
function native(msg) {
    if(phone) Phone.event(msg);
    else if(local.readyState===1) local.send(msg);
}
function status(msg){native("status:"+msg);}
function reset(){
    clearInterval(heartbeat);heartbeat=null;
    clearTimeout(timeout);
    if(broker){broker.onclose=null;broker.close();broker=null;}
    if(peer){peer.onconnectionstatechange=null;peer.close();peer=null;}
    channels={};connected=false;ready=false;attempt="";
    native("closed");
}
function again(reason){
    if(stopped)return;
    reset();clearTimeout(retry);
    status(reason);
    retry=setTimeout(start,5000);
}
function stop(){
    stopped=true;clearTimeout(retry);reset();
    if(!phone)window.close();
}
// MQTT 3.1.1 over TLS WebSocket. Clean session, QoS 0, no retained messages.
function field(s){
    const b=enc.encode(s);
    return join([b.length>>8,b.length&255],b);
}
function packet(type,...parts){
    const data=join(...parts), head=[type];
    let n=data.length;
    do{head.push((n&127)|(n>127?128:0));n>>=7;}while(n);
    broker.send(join(head,data));
}
async function signal(body){
    const ws=broker, iv=bytes(12);
    const data=await crypto.subtle.encrypt({name:"AES-GCM",iv},key,
        enc.encode(JSON.stringify({...body,ts:Date.now()})));
    if(ws===broker && ws.readyState===1)
        packet(48,field(topic+(phone?"pc":"phone")),iv,new Uint8Array(data));
}
async function receive(data){
    if(data.length<29 || data.length>32768)return;
    const ws=broker;
    let m;
    try{
        const plain=await crypto.subtle.decrypt({name:"AES-GCM",iv:data.slice(0,12)},key,data.slice(12));
        m=JSON.parse(dec.decode(plain));
    }catch{return;}
    if(ws!==broker || !Number.isFinite(m.ts) || Math.abs(Date.now()-m.ts)>90000)return;
    if(!phone && m.kind==="hello" && !peer && /^[a-f0-9]{32}$/.test(m.id)){
        attempt=m.id;
        const p=createPeer();
        for(const name of ["control","3141","3145","3147"])bind(p,p.createDataChannel(name));
        await offer(p,true);
    }else if(phone && m.kind==="offer" && m.id===attempt && !peer){
        const p=createPeer();
        await p.setRemoteDescription({type:"offer",sdp:m.sdp});
        await offer(p,false);
    }else if(!phone && m.kind==="answer" && m.id===attempt && peer?.signalingState==="have-local-offer"){
        await peer.setRemoteDescription({type:"answer",sdp:m.sdp});
    }
}
function createPeer(){
    status("Connecting directly…");
    const iceServers=[{urls:"stun:stun.l.google.com:19302"}];
    if(!phone && relay)iceServers.push(relay);
    const p=peer=new RTCPeerConnection({iceServers});
    p.ondatachannel=e=>bind(p,e.channel);
    p.onconnectionstatechange=()=>{
        if(peer===p && ["failed","disconnected","closed"].includes(p.connectionState))again("Connection lost · retrying");
    };
    clearTimeout(timeout);
    timeout=setTimeout(()=>again("Direct connection failed · retrying"),30000);
    return p;
}
async function offer(p,initiator){
    await p.setLocalDescription(initiator?await p.createOffer():await p.createAnswer());
    if(p.iceGatheringState!=="complete")await new Promise(resolve=>{
        p.onicegatheringstatechange=()=>{if(p.iceGatheringState==="complete")resolve();};
        setTimeout(resolve,6000);
    });
    if(peer===p)await signal({kind:initiator?"offer":"answer",id:attempt,sdp:p.localDescription.sdp});
}
function bind(p,c){
    if(!["control","3141","3145","3147"].includes(c.label))return c.close();
    const name=c.label;
    channels[name]=c;c.binaryType="arraybuffer";
    c.onclose=()=>{if(peer===p)again("Disconnected · retrying");};
    const opened=c.onopen=()=>{
        if(p!==peer||connected||Object.values(channels).filter(v=>v.readyState==="open").length!==4)return;
        connected=true;clearTimeout(timeout);clearInterval(heartbeat);
        broker.onclose=null;broker.close();broker=null;
        status("Waiting for PC approval");
        native("paired:"+attempt.slice(-6));
    };
    if(c.readyState==="open")opened();
    c.onmessage=({data})=>{
        if(peer!==p)return;
        if(name==="control"){
            if(typeof data!=="string"||data.length>128)return;
            if(phone && data==="approved")ready=true;
            if(ready && (phone || /^power:[a-z0-9]+$/.test(data) || /^close:314[157]$/.test(data)))native(data);
        }else if(ready && data instanceof ArrayBuffer && data.byteLength<=16384){
            if(phone)Phone.write(+name,btoa(String.fromCharCode(...new Uint8Array(data))));
            else local.send(join([+name-3140],new Uint8Array(data)));
        }
    };
}
function send(msg){
    if(!connected)return;
    if(!phone && msg==="approved")ready=true;
    if(ready)channels.control.send(msg);
}
function stream(port,base64){
    const c=channels[port];
    if(!ready||!c||c.readyState!=="open")return;
    if(c.bufferedAmount>2097152){again("Network overloaded · retrying");return;}
    c.send(Uint8Array.from(atob(base64),x=>x.charCodeAt(0)));
}
function start(){
    if(stopped)return;
    status("Contacting signaling service…");
    const ws=broker=new WebSocket("wss://mqtt.iotbhai.io/mqtt","mqtt");
    ws.binaryType="arraybuffer";
    timeout=setTimeout(()=>again("Signaling unavailable ? retrying"),15000);
    ws.onclose=()=>{if(ws===broker)again("Signaling unavailable ? retrying");};
    ws.onopen=()=>packet(16,field("MQTT"),[4,2,0,45],field("fr"+hex(bytes(10))));
    let buf=new Uint8Array();
    ws.onmessage=e=>{
        if(ws!==broker)return;
        buf=join(buf,new Uint8Array(e.data));
        while(buf.length>=2){
            let i=1,len=0,mult=1,v;
            do{
                if(i>=buf.length)return;
                v=buf[i++];len+=(v&127)*mult;mult*=128;
                if(i>5||len>65536)return ws.close();
            }while(v&128);
            if(buf.length<i+len)return;
            const t=buf[0],body=buf.slice(i,i+len);
            buf=buf.slice(i+len);
            if(t===32&&body[1]===0)packet(130,[0,1],field(topic+(phone?"phone":"pc")),[0]);
            if(t===144&&body[2]===0&&!heartbeat){
                clearTimeout(timeout);
                status(phone?"Waiting for PC?":"Waiting for phone?");
                attempt=hex(bytes(16));
                const tick=()=>{
                    if(ws!==broker||ws.readyState!==1)return;
                    if(phone&&!peer)signal({kind:"hello",id:attempt});else packet(192);
                };
                tick();heartbeat=setInterval(tick,phone?8000:20000);
            }
            if(t===48 && body.length>2)receive(body.slice(2+256*body[0]+body[1])).catch(()=>{
                if(ws===broker)again("Handshake failed ? retrying");
            });
        }
    };
}
async function init(code){
    secret=code;
    const digest=async label=>new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(label+code)));
    key=await crypto.subtle.importKey("raw",await digest("fastroller-key-v1:"),"AES-GCM",false,["encrypt","decrypt"]);
    topic="fr-"+hex(await digest("fastroller-topic-v1:"))+"-";
    start();
}
if(!phone){
    local=new WebSocket("ws://"+location.host+location.pathname+"bridge");
    local.binaryType="arraybuffer";
    local.onclose=stop;
    local.onmessage=e=>{
        if(typeof e.data==="string"){
            if(!secret){
                const config=JSON.parse(e.data);
                relay=config.relay;
                init(config.key);
            }
            else send(e.data);
        }else if(ready){
            const b=new Uint8Array(e.data),c=channels[3140+b[0]];
            if(c&&c.readyState==="open")c.send(b.slice(1));
        }
    };
}
