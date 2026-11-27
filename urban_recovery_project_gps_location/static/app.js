let currentZones = [];
let selectedZone = null;
let sensorData = [];
let sensorMode = "DEMO";
const $ = (id) => document.getElementById(id);
const statusClass = (status) => String(status).toLowerCase();
const statusTextClass = (status) => String(status).toLowerCase() + "-text";
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

function meter(value) {
  return `<div class="meter"><span>${value}</span><div class="meter-track"><i style="width:${value}%"></i></div></div>`;
}

async function loadZones() {
  const button = $("refreshBtn");
  if (button) { button.disabled = true; button.textContent = "Refreshing…"; }
  try {
    const response = await fetch("/api/zones");
    if (!response.ok) throw new Error("Server returned " + response.status);
    const payload = await response.json();
    currentZones = payload.zones || [];
    renderDashboard(payload);
    await loadSensorData();
  } catch (err) {
    console.error(err);
    if (button) alert("Could not load readings. Make sure Flask is running. " + err.message);
  } finally {
    if (button) { button.disabled = false; button.textContent = "↻ Refresh data"; }
  }
}

function renderDashboard(payload) {
  const zones = payload.zones || [];
  $("zoneCount").textContent = zones.length;
  $("criticalCount").textContent = zones.filter(z => z.status === "Critical").length;
  $("averageScore").textContent = zones.length ? (zones.reduce((s,z) => s + z.score, 0) / zones.length).toFixed(1) : "0";
  $("lastUpdated").textContent = new Date(payload.updated_at).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"});
  $("zoneSubtext").textContent = "Updated " + new Date(payload.updated_at).toLocaleTimeString();
  $("zoneMarkers").innerHTML = zones.map(z =>
    `<button class="zone-marker ${statusClass(z.status)} ${selectedZone===z.id?'selected':''}" style="left:${z.x}%;top:${z.y}%" data-zone="${z.id}" title="${escapeHtml(z.name)}: score ${z.score}">${z.id}</button>`
  ).join("");
  $("priorityList").innerHTML = [...zones].sort((a,b)=>b.score-a.score).map((z,i)=>
    `<div class="priority-item ${selectedZone===z.id?'selected':''}" data-zone="${z.id}"><div class="rank">${i+1}</div><div><div class="priority-name">${escapeHtml(z.name)}</div><div class="priority-meta">${escapeHtml(z.building)} · ${z.id}</div></div><div><div class="score">${z.score}</div><div class="status-text ${statusTextClass(z.status)}">${z.status.toUpperCase()}</div></div></div>`
  ).join("");
  $("zoneTable").innerHTML = zones.map(z =>
    `<tr data-zone="${z.id}"><td><span class="zone-name">${escapeHtml(z.id)} · ${escapeHtml(z.name)}</span></td><td>${meter(z.waste)}</td><td>${meter(z.drainage)}</td><td>${meter(z.blockage)}</td><td>${meter(z.hazard)}</td><td><b>${z.score}/100</b></td><td><span class="status-pill ${statusClass(z.status)}">${z.status}</span></td></tr>`
  ).join("");
  document.querySelectorAll("[data-zone]").forEach(el => el.addEventListener("click", () => selectZone(el.dataset.zone)));
  if (!selectedZone || !zones.some(z => z.id === selectedZone)) selectedZone = [...zones].sort((a,b)=>b.score-a.score)[0]?.id || null;
  if (selectedZone) selectZone(selectedZone);
}

function selectZone(id) {
  selectedZone = id;
  const z = currentZones.find(item => item.id === id);
  if (!z) return;
  document.querySelectorAll(".zone-marker").forEach(el => el.classList.toggle("selected", el.dataset.zone === id));
  document.querySelectorAll(".priority-item").forEach(el => el.classList.toggle("selected", el.dataset.zone === id));
  $("detailTitle").textContent = `${z.id} · ${z.name}`;
  $("detailDescription").textContent = `${z.building} — cleanup status: ${z.status}.`;
  $("detailMetrics").innerHTML = [["Waste level",z.waste+"%"],["Drainage risk",z.drainage+"%"],["Blockage",z.blockage+"%"],["Hazard",z.hazard+"%"],["Priority score",z.score+"/100"],["Recommended action",z.status==="Critical"?"Clean urgently":z.status==="Moderate"?"Schedule cleanup":"Routine check"]].map(([label,value])=>`<div class="metric-box"><span>${label}</span><b>${value}</b></div>`).join("");
  const selector = $("sensorZone");
  if (selector && selector.value !== id) selector.value = id;
  updateSensorDashboard();
  drawSensorCharts(id);
}

function demoSensorFor(zoneId) {
  const z = currentZones.find(x => x.id === zoneId) || currentZones[0];
  if (!z) return {waste:0,water_level:0,temperature:0,humidity:0,created_at:null};
  return {waste:z.waste,water_level:z.drainage,temperature:28+(Number(zoneId.slice(1))*1.3),humidity:55+(Number(zoneId.slice(1))*3),created_at:null};
}

async function loadSensorData() {
  try {
    const response = await fetch("/api/sensor-latest");
    if (!response.ok) throw new Error("Sensor API returned " + response.status);
    const data = await response.json();
    sensorData = data.sensors || [];
    sensorMode = data.mode || (sensorData.length ? "HARDWARE" : "DEMO");
  } catch (error) {
    console.error("Sensor API error:", error);
    sensorData = []; sensorMode = "DEMO";
  }
  updateSensorDashboard();
  if ($("sensorZone")) await drawSensorCharts($("sensorZone").value || selectedZone || "Z1");
}

function updateSensorDashboard() {
  const zoneId = $("sensorZone")?.value || selectedZone || "Z1";
  const real = sensorData.find(item => item.zone_id === zoneId);
  const reading = real || demoSensorFor(zoneId);
  const isHardware = Boolean(real);
  $("sensorMode").textContent = isHardware ? "HARDWARE DATA" : "DEMO DATA";
  $("waterValue").textContent = `${Number(reading.water_level).toFixed(0)}%`;
  $("wasteValue").textContent = `${Number(reading.waste).toFixed(0)}%`;
  $("temperatureValue").textContent = `${Number(reading.temperature).toFixed(1)}°C`;
  $("humidityValue").textContent = `${Number(reading.humidity).toFixed(0)}%`;
  $("waterBar").style.width = `${Math.max(0,Math.min(100,reading.water_level))}%`;
  $("wasteBar").style.width = `${Math.max(0,Math.min(100,reading.waste))}%`;
  $("waterStatus").textContent = reading.water_level >= 70 ? "High water level" : "Normal water level";
  $("wasteStatus").textContent = reading.waste >= 80 ? "Waste collection needed" : "Waste level acceptable";
  const alerts=[];
  if (reading.water_level >= 70) alerts.push("Water level is high");
  if (reading.waste >= 80) alerts.push("Waste level is high");
  $("sensorAlert").textContent = alerts.length ? alerts.join(" · ") : "No sensor alerts for this zone";
  $("sensorTimestamp").textContent = isHardware && reading.created_at ? `Last hardware update: ${new Date(reading.created_at).toLocaleString()}` : "Demo values are illustrative and are not saved as hardware readings.";
}

async function drawSensorCharts(zoneId) {
  const charts = [
    {id:"waterChart",meta:"waterChartMeta",key:"water_level",label:"Water level"},
    {id:"wasteChart",meta:"wasteChartMeta",key:"waste",label:"Waste level"},
    {id:"temperatureChart",meta:"temperatureChartMeta",key:"temperature",label:"Temperature"},
    {id:"humidityChart",meta:"humidityChartMeta",key:"humidity",label:"Humidity"}
  ];
  try {
    const response=await fetch(`/api/sensor-history?zone_id=${encodeURIComponent(zoneId)}&limit=30`);
    if(!response.ok) throw new Error("History API returned "+response.status);
    const data=await response.json();
    const history=data.readings||[];
    charts.forEach(chart=>{
      const target=$(chart.id), meta=$(chart.meta);
      if(!target||!meta) return;
      if(!history.length){target.textContent="No saved hardware readings yet";meta.textContent="Waiting for ESP32 data";return;}
      const values=history.map(row=>Number(row[chart.key]));
      const width=600,height=160,pad=22,min=Math.min(...values),max=Math.max(...values),range=Math.max(max-min,1);
      const points=values.map((value,index)=>{
        const x=pad+(index/Math.max(values.length-1,1))*(width-pad*2);
        const y=height-pad-((value-min)/range)*(height-pad*2);
        return `${x},${y}`;
      }).join(" ");
      const single=values.length===1;
      const y=height-pad-((values[0]-min)/range)*(height-pad*2);
      target.innerHTML=`<svg class="history-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${chart.label} history"><line x1="${pad}" y1="${height-pad}" x2="${width-pad}" y2="${height-pad}" stroke="#dce4ef"/><polyline points="${points}" fill="none" stroke="#3478e5" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>${single?`<circle cx="${width/2}" cy="${y}" r="6" fill="#3478e5"/>`:""}</svg>`;
      meta.textContent=`${values.length} saved readings · Latest: ${values[values.length-1].toFixed(1)}`;
    });
    $("historyMode").textContent=history.length?"SAVED HISTORY":"WAITING FOR HARDWARE";
  } catch(error) {
    console.error("History error:",error);
    charts.forEach(chart=>{if($(chart.id)) $(chart.id).textContent="Unable to load history";if($(chart.meta)) $(chart.meta).textContent="Check Flask server";});
  }
}

$("refreshBtn")?.addEventListener("click",loadZones);
$("sensorZone")?.addEventListener("change",()=>{updateSensorDashboard();drawSensorCharts($("sensorZone").value);});
loadZones();
setInterval(loadZones,20000);
