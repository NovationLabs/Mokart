import React from 'react';
import {
    breadboardContacts, circuitParts, circuitWires, diagramComponents, diagramViewBox,
    DiagramPart, Point, wireRoute,
} from './circuitData';

export { diagramViewBox };

type Props = { selected: string | null; onSelect: (id: string) => void };
type Box = [number, number, number, number];
const metal = '#d3d7cb';
const accent = '#a3e635';
const boardEdge = '#567067';
const holes = breadboardContacts.map(([x,y])=>`M${x-1.65} ${y-1.65}h3.3v3.3h-3.3z`).join('');
const font = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

function Text({x,y,children,size=8,fill='#bdc9bd',weight=500,anchor='middle'}: {
    x:number;y:number;children:React.ReactNode;size?:number;fill?:string;
    weight?:number;anchor?:'start'|'middle'|'end'
}) {
    return <text x={x} y={y} fill={fill} fontSize={size} fontWeight={weight}
        fontFamily={font} textAnchor={anchor} dominantBaseline="middle" pointerEvents="none">{children}</text>;
}

function Pads({points,r=2.6}: {points:Point[];r?:number}) {
    return <g pointerEvents="none">{points.map(([x,y],i)=><g key={i}>
        <circle cx={x} cy={y} r={r+.7} fill="#756741" />
        <circle cx={x} cy={y} r={r} fill={metal} stroke="#7c8981" strokeWidth=".5" />
        <circle cx={x} cy={y} r={r*.38} fill="#2a302d" />
    </g>)}</g>;
}

function Breadboard() {
    return <>
        <rect x="-166" y="-96" width="652" height="192" rx="8" fill="#d4dbce" stroke="#a1ad9e" strokeWidth="1.5"/>
        <rect x="-162" y="-92" width="644" height="184" rx="5" fill="#e8ede3" />
        <rect x="-159" y="-5" width="638" height="10" rx="3" fill="#bcc8bb"/>
        <path d="M-156 -60H476 M-156 60H476" stroke="#bfcabc" strokeWidth="2"/>
        {[-84,66].map(y=><g key={y} stroke="#d75e51" strokeWidth="2" strokeLinecap="round">
            <path d={`M-142 ${y}H151 M169 ${y}H474`}/>
        </g>)}
        {[-66,84].map(y=><g key={y} stroke="#507eae" strokeWidth="2" strokeLinecap="round">
            <path d={`M-142 ${y}H151 M169 ${y}H474`}/>
        </g>)}
        <path d={holes} fill="#293832" fillOpacity=".88"/>
        {Array.from({length:63},(_,i)=>i).filter(i=>i===0||(i+1)%10===0||i===62).map(i=>
            <g key={i}>
                <Text x={-150+10*i} y={-57} size={5.5} fill="#52645a">{i+1}</Text>
                <Text x={-150+10*i} y={57} size={5.5} fill="#52645a">{i+1}</Text>
            </g>)}
        {[[-80,'+'],[-70,'−'],[70,'+'],[80,'−']].map(([y,label],i)=>
            <g key={i}><Text x={-157} y={Number(y)} size={6} fill="#52645a">{label}</Text>
                <Text x={479} y={Number(y)} size={6} fill="#52645a">{label}</Text></g>)}
    </>;
}

function Esp32({part}:{part:DiagramPart}) {
    const labels=['EN','VP','VN','D34','D35','D32','D33','D25','D26','D27','D14','D12','D13','GND','VIN',
        'D23','D22','TX0','RX0','D21','D19','D18','D5','TX2','RX2','D4','D2','D15','GND','3V3'];
    return <>
        <rect x="-37" y="-96" width="74" height="181" rx="4" fill="#203128" stroke={boardEdge} strokeWidth="1.4"/>
        <rect x="-34" y="-92" width="68" height="29" rx="2" fill="#25382d"/>
        <path d="M-24 -82h9v-7h8v7h8v-7h8v7h8v-7h8v10" stroke="#d7b96a" strokeWidth="2" fill="none"/>
        <rect x="-29" y="-62" width="58" height="49" rx="3" fill="#b7c0ba" stroke="#8d9e94"/>
        <path d="M-24 -53H24 M-24 -49H24" stroke="#cfdbd2" strokeWidth="1.1"/>
        <Text x={0} y={-38} size={8.5} fill="#2f4339" weight={750}>ESP32</Text>
        <Text x={0} y={-28} size={5.8} fill="#354c40">WROOM-32</Text>
        <rect x="-13" y="6" width="26" height="29" rx="2" fill="#101914" stroke="#4d5d51"/>
        {[-9,-4,1,6,11].map(x=><g key={x} stroke="#a9b3a9" strokeWidth="1">
            <path d={`M${x} 4v4 M${x} 33v4`}/>
        </g>)}
        <rect x="-25" y="44" width="19" height="15" rx="2" fill="#283934" stroke="#5a7468"/>
        <rect x="12" y="43" width="12" height="12" rx="2" fill="#0c1610" stroke="#4c6556"/>
        <rect x="-12" y="70" width="24" height="18" rx="3" fill="#bdc8bf" stroke="#859489"/>
        <rect x="-8" y="82" width="16" height="3.5" rx="2" fill="#28332d"/>
        <circle cx="-24" cy="71" r="3.5" fill="#19221d" stroke="#adbbad"/>
        <circle cx="24" cy="71" r="3.5" fill="#19221d" stroke="#adbbad"/>
        {part.pins.map(([x,y],i)=><g key={i}>
            <path d={`M${x} ${y}h${i<15?8:-8}`} stroke="#c9ac61" strokeWidth="1.2"/>
            <Text x={i<15?-30:30} y={y} size={5.6} anchor={i<15?'start':'end'}
                fill={[7,8,28,29].includes(i)?'#d3f0a0':'#b5c6b8'}>{labels[i]}</Text>
        </g>)}
        <Pads points={part.pins} r={2.5}/>
    </>;
}

function OLED({part}:{part:DiagramPart}) {
    return <>
        <rect x="-36" y="-36" width="72" height="72" rx="3" fill="#245f85" stroke="#7badc1" strokeWidth="1.2"/>
        <rect x="-30" y="-21" width="60" height="47" rx="3" fill="#101b1b" stroke="#41646e"/>
        <rect x="-25" y="-16" width="50" height="37" rx="1" fill="#091313" />
        <path d="M-18 29h36" stroke="#b98e49" strokeWidth="2"/>
        <Text x={0} y={-29} size={6.3} fill="#e4f2ed">SSD1306</Text>
        {part.pins.map(([x,y],i)=><g key={i}><path d={`M${x} ${y}v8`} stroke="#c7ab68" strokeWidth="1.2"/>
            <Text x={x} y={-34} size={5} fill="#edf8f2">{['GND','VCC','SCL','SDA'][i]}</Text></g>)}
        <Pads points={part.pins} r={2.3}/>
        {[-29,29].map(x=><circle key={x} cx={x} cy="29" r="2.5" fill="#172f3a" stroke="#9abdc8" />)}
    </>;
}

function IMU({part}:{part:DiagramPart}) {
    return <>
        <rect x="-42" y="-29" width="84" height="58" rx="3.5" fill="#235e82" stroke="#7eaaba" strokeWidth="1.3"/>
        <circle cx="-34" cy="-20" r="4.2" fill="#183643" stroke="#b0c9d0"/>
        <circle cx="34" cy="-20" r="4.2" fill="#183643" stroke="#b0c9d0"/>
        <rect x="-13" y="-10" width="26" height="26" rx="2.5" fill="#121d19" stroke="#9ba79f"/>
        {[-10,-5,0,5,10].map(y=><g key={y} stroke="#a3b8b1" strokeWidth="1.2">
            <path d={`M-16 ${y}h3 M13 ${y}h3`}/>
        </g>)}
        <rect x="20" y="7" width="10" height="5.5" fill="#c8ad72" rx="1"/>
        <path d="M-25 -2v14h14 M15 -5h11v6" stroke="#80b2b5" strokeWidth=".9" fill="none"/>
        <Text x={0} y={-20} size={6.6} fill="#e8f4ef">MPU-6050</Text>
        {part.pins.map(([x,y],i)=>
            <g key={i}><path d={`M${x} ${y}v-6`} stroke="#c1a267" strokeWidth="1.1"/>
                {i<4 && <Text x={x} y={21} size={5.4} fill="#e8f4ef">{['VCC','GND','SCL','SDA'][i]}</Text>}</g>)}
        <Pads points={part.pins} r={2.2}/>
    </>;
}

function PowerModule({part}:{part:DiagramPart}) {
    return <>
        <rect x="-70" y="-98" width="136" height="196" rx="5" fill="#27694b" stroke="#83a98f" strokeWidth="1.3"/>
        {[-60,53].flatMap(x=>[-88,88].map(y=><circle key={`${x}:${y}`} cx={x} cy={y} r="3" fill="#1a4430" stroke="#9eb6a6"/>))}
        <rect x="-82" y="-31" width="35" height="35" rx="5" fill="#202a24" stroke="#85978a"/>
        <circle cx="-80" cy="-14" r="8.6" fill="#090f0c" stroke="#99a59a" strokeWidth="1.4"/>
        <circle cx="-80" cy="-14" r="2.8" fill="#c2c9c0"/>
        <rect x="-79" y="5" width="35" height="22" rx="2" fill="#bcc8c1" stroke="#6f8176"/>
        <rect x="-76" y="9" width="29" height="14" rx="2" fill="#15241e" />
        <rect x="-70" y="13" width="20" height="6" rx="1" fill="#577774"/>
        <rect x="-45" y="-58" width="22" height="18" rx="2" fill="#182b21" stroke="#7f987e"/>
        <rect x="-38" y="-55" width="9" height="12" rx="1.5" fill="#c4cfb5"/>
        <g fill="#182720" stroke="#91ad9a" strokeWidth=".8">
            <rect x="-26" y="-34" width="24" height="21" rx="2" />
            <rect x="-26" y="26" width="24" height="21" rx="2" />
        </g>
        {[-30,30].map(y=><g key={y} stroke="#b9c7ba" strokeWidth="2">
            <path d={`M-1 ${y-4}h7 M-1 ${y}h7 M-1 ${y+4}h7`}/>
        </g>)}
        {[-74,74].map(y=><g key={y}>
            <rect x="23" y={y-9} width="27" height="18" rx="3" fill="#22372b" stroke="#738e69"/>
            <rect x="30" y={y-6} width="15" height="12" rx="2" fill="#adbb68"/>
            <Text x={15} y={y} fill="#d3e3cc" size={6}>3.3</Text>
        </g>)}
        <circle cx="-11" cy="-49" r="3.5" fill="#b6d49b" stroke="#d0e3c1"/>
        <Text x={25} y={-39} size={7.5} weight={700} fill="#d5e6cd">MB102</Text>
        <Text x={25} y={38} size={6.5} fill="#d5e6cd">3.3 V</Text>
        <Pads points={part.pins.slice(2,6)} r={3.5}/>
        <Pads points={part.pins.slice(7)} r={2.2}/>
    </>;
}

function Battery({part}:{part:DiagramPart}) {
    return <>
        <rect x="-27" y="-39" width="54" height="88" rx="5" fill="#374039" stroke="#9bada0" strokeWidth="1.2"/>
        <path d="M-26 -16V-34q0-4 4-4H22q4 0 4 4V-16z" fill="#c7a25e"/>
        <rect x="-23" y="-43" width="46" height="5" rx="1.5" fill="#8e998f"/>
        <circle cx="-12" cy="-46" r="5" fill="#d2d9cc" stroke="#58695a"/>
        <circle cx="12" cy="-46" r="7" fill="#d2d9cc" stroke="#58695a"/>
        <Text x={-12} y={-27} size={9} fill="#2d392d" weight={700}>+</Text>
        <Text x={12} y={-27} size={9} fill="#2d392d" weight={700}>−</Text>
        <Text x={0} y={4} size={15} fill="#f0f5ec" weight={750}>9 V</Text>
        <Text x={0} y={21} size={7} fill="#d2dccf">PP3</Text>
        <Text x={0} y={33} size={5.5} fill="#b8c9b9">ALKALINE</Text>
        <Pads points={part.pins} r={2.5}/>
    </>;
}

function DCPlug({part}:{part:DiagramPart}) {
    return <>
        <path d="M-46 -10 Q-24 -10 -12 0 M-46 10 Q-24 10 -12 0 M-12 0H29" stroke="#303d35" strokeWidth="7" fill="none" strokeLinecap="round"/>
        <path d="M-46 -10Q-25 -10 -12 0" stroke="#d76655" strokeWidth="3.2" fill="none" strokeLinecap="round"/>
        <path d="M-46 10Q-25 10 -12 0" stroke="#18241d" strokeWidth="3.2" fill="none" strokeLinecap="round"/>
        <rect x="22" y="-10" width="23" height="20" rx="3" fill="#222c25" stroke="#a7b6a5"/>
        <path d="M26 -9v18 M31 -9v18 M36 -9v18" stroke="#5d6f61" strokeWidth="1.3"/>
        <rect x="45" y="-5" width="20" height="10" rx="2" fill="#b3bdb5" stroke="#728878"/>
        <rect x="-52" y="-14" width="12" height="8" rx="3" fill="#c1473c"/>
        <rect x="-52" y="6" width="12" height="8" rx="3" fill="#202b22" stroke="#647466"/>
        <Pads points={part.pins.slice(2)} r={2}/>
    </>;
}

const bounds: Record<string,Box> = {
    breadboard:[-166,-96,652,192], esp32:[-44,-99,88,190], oled:[-38,-44,76,82],
    imu:[-44,-31,88,65], mb102:[-84,-100,152,200], battery:[-31,-54,62,106],
    dcplug:[-54,-17,120,34],
};

function Part({part, selected, onSelect}: {part:DiagramPart;selected:boolean;onSelect:(id:string)=>void}) {
    const title=circuitParts.find(p=>p.id===part.id)?.label || part.id;
    const [x,y,w,h]=bounds[part.id];
    return <g transform={`translate(${part.x} ${part.y}) rotate(${part.rotation*90}) scale(${part.scale})`}
        data-part-id={part.id} className="mk-diagram-part" role="button" aria-label={title} aria-pressed={selected}
        tabIndex={0} style={{cursor:'pointer'}} onClick={e=>{e.stopPropagation();onSelect(part.id)}}
        onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();onSelect(part.id)}}}>
        <title>{title}</title>
        <rect className="mk-diagram-hit" x={x} y={y} width={w} height={h} rx="6" fill="transparent" pointerEvents="all"/>
        {part.id==='breadboard' ? <Breadboard/> : part.id==='esp32' ? <Esp32 part={part}/> :
            part.id==='oled' ? <OLED part={part}/> : part.id==='imu' ? <IMU part={part}/> :
            part.id==='mb102' ? <PowerModule part={part}/> : part.id==='battery' ? <Battery part={part}/> : <DCPlug part={part}/>}
        {selected && <rect x={x-3} y={y-3} width={w+6} height={h+6} rx="8" fill="none"
            stroke={accent} strokeWidth="2.4" pointerEvents="none"/>}
    </g>;
}

const annotations = [
    {id:'esp32',x:543,y:-35,heading:'CONTROL',label:'ESP32 DevKit',end:821},
    {id:'oled',x:543,y:125,heading:'DISPLAY',label:'SSD1306',end:748},
    {id:'imu',x:543,y:282,heading:'MOTION',label:'MPU-6050',end:745},
    {id:'mb102',x:543,y:357,heading:'REGULATION',label:'MB102 · 3.3 V',end:766},
];

// Explicit leads to the strips serving mechanically seated modules.
const implicitPowerWires: Record<string, string[]> = {
    esp32:['wire-5','wire-6'], oled:['wire-7','wire-8'],
    imu:['wire-9','wire-10'], mb102:['wire-1','wire-2','wire-3','wire-4'],
};

/** Original, inspectable diagram: all explicit wire endpoints and routing come from immutable Build V1 data.
 * This component does not run a simulator or represent live measurements. */
export default function CircuitDiagram({selected,onSelect}:Props) {
    const board=diagramComponents.find(c=>c.id==='breadboard')!;
    // Render board below all seated hardware; the barrel connector above supply jack.
    const order=['esp32','oled','imu','mb102','battery','dcplug'];
    return <g data-circuit-diagram="v1">
        <Part part={board} selected={selected===board.id} onSelect={onSelect}/>
        {annotations.map(a=><g key={a.id} pointerEvents="none" aria-hidden="true">
            <Text x={a.x} y={a.y} anchor="start" size={15} weight={750} fill={selected===a.id?accent:'#91a99a'}>{a.heading}</Text>
            <Text x={a.x} y={a.y+25} anchor="start" size={23} weight={700} fill={selected===a.id?'#d8f99b':'#e2ece2'}>{a.label}</Text>
            <path d={`M${a.x} ${a.y+42}H${a.end}`} stroke={selected===a.id?accent:'#54715e'} strokeWidth=".85"
                strokeDasharray="3 4" fill="none"/>
        </g>)}
        {order.map(id=><Part key={id} part={diagramComponents.find(c=>c.id===id)!} selected={selected===id} onSelect={onSelect}/>)}
        <g aria-hidden="true" pointerEvents="none">
            {circuitWires.map(w=>{
                const ends=wireRoute(w);
                const points=ends.map(([x,y])=>`${x},${y}`).join(' ');
                const active=selected===w.a.partId||selected===w.b.partId||Boolean(selected && implicitPowerWires[selected]?.includes(w.id));
                const [start,end]=[ends[0],ends[ends.length-1]];
                return <g key={w.id} data-wire-id={w.id} data-active={active ? "true" : undefined}>
                    <title>{w.label} · {w.gauge} AWG</title>
                    <polyline points={points} fill="none" stroke={w.sourceColor==='black'?'#b5c2ae':'#15241a'}
                        strokeWidth={active?6:5} opacity=".96" strokeLinejoin="round" strokeLinecap="round"/>
                    <polyline points={points} fill="none" stroke={w.color} strokeWidth={active?3.7:2.8}
                        strokeLinejoin="round" strokeLinecap="round"/>
                    {[start,end].map(([x,y],i)=><circle key={i} cx={x} cy={y} r={active?3.2:2.5}
                        fill={w.color} stroke={w.sourceColor==='black'?'#b5c2ae':'#15241a'} strokeWidth=".8"/>)}
                </g>;
            })}
        </g>
    </g>;
}
