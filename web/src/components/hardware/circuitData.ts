// Sanitized, immutable geometry from Leo's published Zen Circuit Lab Mokart Build V1.
// Source: https://zencircuitlab.com/p/3jah6vipwr (public project, 7 components / 14 wires).
// Only component coordinates, terminal positions and wire routing retained.
// The firmware sketch, device state, and unrelated project metadata are deliberately excluded.
export const hardwareBuild = { version: 'V1', projectId: '3jah6vipwr' };
export const diagramViewBox = [526, -137, 496, 856] as const;

export type Point = [number, number];
export type DiagramPart = {
    id: string; sourceId: number; type: string;
    x: number; y: number; rotation: number; scale: number; pins: Point[];
};
export type TerminalRef = { partId: string; terminal: number };
export type DiagramWire = {
    id: string; label: string; a: TerminalRef; b: TerminalRef;
    color: string; sourceColor: string; gauge: string; points: Point[];
};

export const diagramComponents: DiagramPart[] = [
    {
        "id": "breadboard",
        "sourceId": 9,
        "type": "breadboard",
        "x": 870,
        "y": 360,
        "rotation": 3,
        "scale": 1,
        "pins": []
    },
    {
        "id": "dcplug",
        "sourceId": 17,
        "type": "dcplug",
        "x": 856,
        "y": 620,
        "rotation": 3,
        "scale": 1,
        "pins": [
            [
                60,
                -3
            ],
            [
                60,
                3
            ],
            [
                -46,
                -10
            ],
            [
                -46,
                10
            ]
        ]
    },
    {
        "id": "esp32",
        "sourceId": 41,
        "type": "esp32",
        "x": 870,
        "y": 0,
        "rotation": 0,
        "scale": 1,
        "pins": [
            [
                -40,
                -70
            ],
            [
                -40,
                -60
            ],
            [
                -40,
                -50
            ],
            [
                -40,
                -40
            ],
            [
                -40,
                -30
            ],
            [
                -40,
                -20
            ],
            [
                -40,
                -10
            ],
            [
                -40,
                0
            ],
            [
                -40,
                10
            ],
            [
                -40,
                20
            ],
            [
                -40,
                30
            ],
            [
                -40,
                40
            ],
            [
                -40,
                50
            ],
            [
                -40,
                60
            ],
            [
                -40,
                70
            ],
            [
                40,
                -70
            ],
            [
                40,
                -60
            ],
            [
                40,
                -50
            ],
            [
                40,
                -40
            ],
            [
                40,
                -30
            ],
            [
                40,
                -20
            ],
            [
                40,
                -10
            ],
            [
                40,
                0
            ],
            [
                40,
                10
            ],
            [
                40,
                20
            ],
            [
                40,
                30
            ],
            [
                40,
                40
            ],
            [
                40,
                50
            ],
            [
                40,
                60
            ],
            [
                40,
                70
            ]
        ]
    },
    {
        "id": "oled",
        "sourceId": 14,
        "type": "ssd1306",
        "x": 790,
        "y": 160,
        "rotation": 1,
        "scale": 1,
        "pins": [
            [
                -20,
                -40
            ],
            [
                -10,
                -40
            ],
            [
                0,
                -40
            ],
            [
                10,
                -40
            ]
        ]
    },
    {
        "id": "imu",
        "sourceId": 62,
        "type": "mpu6050",
        "x": 950,
        "y": 315,
        "rotation": 1,
        "scale": 1,
        "pins": [
            [
                -35,
                30
            ],
            [
                -25,
                30
            ],
            [
                -15,
                30
            ],
            [
                -5,
                30
            ],
            [
                5,
                30
            ],
            [
                15,
                30
            ],
            [
                25,
                30
            ],
            [
                35,
                30
            ]
        ]
    },
    {
        "id": "mb102",
        "sourceId": 16,
        "type": "mb102",
        "x": 870,
        "y": 480,
        "rotation": 3,
        "scale": 1,
        "pins": [
            [
                -80,
                -17
            ],
            [
                -80,
                -11
            ],
            [
                0,
                -80
            ],
            [
                0,
                -70
            ],
            [
                0,
                70
            ],
            [
                0,
                80
            ],
            [
                -80,
                15.5
            ],
            [
                35,
                -15
            ],
            [
                45,
                -15
            ],
            [
                35,
                -5
            ],
            [
                45,
                -5
            ],
            [
                35,
                5
            ],
            [
                45,
                5
            ],
            [
                35,
                15
            ],
            [
                45,
                15
            ]
        ]
    },
    {
        "id": "battery",
        "sourceId": 15,
        "type": "battery9",
        "x": 590,
        "y": 510,
        "rotation": 0,
        "scale": 1,
        "pins": [
            [
                -12,
                -46
            ],
            [
                12,
                -46
            ]
        ]
    }
];

export const circuitWires: DiagramWire[] = [
    {
        "id": "wire-1",
        "label": "9 V positive",
        "a": {
            "partId": "dcplug",
            "terminal": 2
        },
        "b": {
            "partId": "battery",
            "terminal": 0
        },
        "color": "#f26959",
        "sourceColor": "red",
        "gauge": "22",
        "points": [
            [
                840,
                670
            ],
            [
                820,
                670
            ],
            [
                750,
                670
            ],
            [
                730,
                430
            ],
            [
                710,
                430
            ],
            [
                580,
                430
            ]
        ]
    },
    {
        "id": "wire-2",
        "label": "Battery return",
        "a": {
            "partId": "dcplug",
            "terminal": 3
        },
        "b": {
            "partId": "battery",
            "terminal": 1
        },
        "color": "#19201c",
        "sourceColor": "black",
        "gauge": "22",
        "points": [
            [
                866,
                688
            ],
            [
                730,
                680
            ],
            [
                730,
                660
            ],
            [
                720,
                460
            ],
            [
                720,
                440
            ],
            [
                602,
                442
            ]
        ]
    },
    {
        "id": "wire-3",
        "label": "Positive rail bridge",
        "a": {
            "partId": "breadboard",
            "terminal": 124
        },
        "b": {
            "partId": "breadboard",
            "terminal": 125
        },
        "color": "#f26959",
        "sourceColor": "red",
        "gauge": "22",
        "points": []
    },
    {
        "id": "wire-4",
        "label": "Ground rail bridge",
        "a": {
            "partId": "breadboard",
            "terminal": 174
        },
        "b": {
            "partId": "breadboard",
            "terminal": 175
        },
        "color": "#19201c",
        "sourceColor": "black",
        "gauge": "22",
        "points": []
    },
    {
        "id": "wire-5",
        "label": "3.3 V supply to controller",
        "a": {
            "partId": "breadboard",
            "terminal": 649
        },
        "b": {
            "partId": "breadboard",
            "terminal": 135
        },
        "color": "#f26959",
        "sourceColor": "red",
        "gauge": "22",
        "points": [
            [
                930,
                70
            ],
            [
                940,
                70
            ]
        ]
    },
    {
        "id": "wire-6",
        "label": "Controller ground",
        "a": {
            "partId": "breadboard",
            "terminal": 659
        },
        "b": {
            "partId": "breadboard",
            "terminal": 186
        },
        "color": "#19201c",
        "sourceColor": "black",
        "gauge": "22",
        "points": [
            [
                930,
                60
            ],
            [
                950,
                60
            ]
        ]
    },
    {
        "id": "wire-7",
        "label": "OLED ground",
        "a": {
            "partId": "breadboard",
            "terminal": 574
        },
        "b": {
            "partId": "breadboard",
            "terminal": 180
        },
        "color": "#19201c",
        "sourceColor": "black",
        "gauge": "22",
        "points": [
            [
                875,
                140
            ],
            [
                930,
                140
            ]
        ]
    },
    {
        "id": "wire-8",
        "label": "OLED 3.3 V",
        "a": {
            "partId": "breadboard",
            "terminal": 564
        },
        "b": {
            "partId": "breadboard",
            "terminal": 129
        },
        "color": "#f26959",
        "sourceColor": "red",
        "gauge": "22",
        "points": [
            [
                875,
                150
            ],
            [
                930,
                150
            ]
        ]
    },
    {
        "id": "wire-9",
        "label": "IMU 3.3 V",
        "a": {
            "partId": "breadboard",
            "terminal": 437
        },
        "b": {
            "partId": "breadboard",
            "terminal": 123
        },
        "color": "#f26959",
        "sourceColor": "red",
        "gauge": "22",
        "points": [
            [
                900,
                280
            ],
            [
                900,
                220
            ],
            [
                940,
                220
            ]
        ]
    },
    {
        "id": "wire-10",
        "label": "IMU ground",
        "a": {
            "partId": "breadboard",
            "terminal": 428
        },
        "b": {
            "partId": "breadboard",
            "terminal": 173
        },
        "color": "#19201c",
        "sourceColor": "black",
        "gauge": "22",
        "points": [
            [
                910,
                290
            ],
            [
                910,
                230
            ],
            [
                950,
                230
            ]
        ]
    },
    {
        "id": "wire-11",
        "label": "SDA (GPIO25) to display",
        "a": {
            "partId": "esp32",
            "terminal": 7
        },
        "b": {
            "partId": "oled",
            "terminal": 3
        },
        "color": "#9fdf62",
        "sourceColor": "green",
        "gauge": "22",
        "points": [
            [
                810,
                0
            ],
            [
                810,
                90
            ],
            [
                840,
                90
            ],
            [
                840,
                170
            ]
        ]
    },
    {
        "id": "wire-12",
        "label": "SCL (GPIO26) to display",
        "a": {
            "partId": "esp32",
            "terminal": 8
        },
        "b": {
            "partId": "oled",
            "terminal": 2
        },
        "color": "#61abf6",
        "sourceColor": "blue",
        "gauge": "22",
        "points": [
            [
                820,
                10
            ],
            [
                820,
                105
            ],
            [
                850,
                105
            ],
            [
                850,
                160
            ]
        ]
    },
    {
        "id": "wire-13",
        "label": "SDA display to IMU",
        "a": {
            "partId": "oled",
            "terminal": 3
        },
        "b": {
            "partId": "imu",
            "terminal": 3
        },
        "color": "#9fdf62",
        "sourceColor": "green",
        "gauge": "22",
        "points": [
            [
                865,
                170
            ],
            [
                865,
                310
            ],
            [
                900,
                310
            ]
        ]
    },
    {
        "id": "wire-14",
        "label": "SCL display to IMU",
        "a": {
            "partId": "oled",
            "terminal": 2
        },
        "b": {
            "partId": "imu",
            "terminal": 2
        },
        "color": "#61abf6",
        "sourceColor": "blue",
        "gauge": "22",
        "points": [
            [
                880,
                160
            ],
            [
                880,
                300
            ],
            [
                900,
                300
            ]
        ]
    }
];

export const circuitParts: {id:string; label:string; description:string; details:string[]}[] = [
    {id:'esp32', label:'ESP32 DevKit', description:'Embedded control and connectivity.', details:['ESP32-WROOM-32 · 30 pins', '3.3 V logic and common ground', 'I²C: GPIO25 SDA · GPIO26 SCL']},
    {id:'imu', label:'Motion sensor', description:'Measures acceleration and angular velocity.', details:['MPU-6050 / GY-521', 'Shared I²C bus · 0x68', '3.3 V power rail']},
    {id:'oled', label:'Driver display', description:'Local visual interface for embedded diagnostics.', details:['SSD1306 · I²C 0x3C', '3.3 V power rail', 'Shared SDA and SCL']},
    {id:'mb102', label:'Power module', description:'Regulates the supply to both breadboard power rails.', details:['MB102 · 3.3 V rail configuration','DC barrel input','Both regulated rails share ground']},
    {id:'battery', label:'9 V battery', description:'Portable nominal supply for Build V1.', details:['PP3 alkaline battery','9 V nominal','Actual voltage and runtime depend on load']},
    {id:'dcplug', label:'DC power connector', description:'Connects the battery to the regulator barrel jack.', details:['5.5 × 2.1 mm male connector','Red: centre positive','Black: sleeve negative']},
    {id:'breadboard', label:'Interconnect platform', description:'Solderless prototype interconnection.', details:['Full-size · 830 contact points','Split power rails with jumpers','Shared supply and signal connections']}
];

// Board coordinates describe the actual 63-column, 10-row, split-rail format in the public export.
// Index order is required to resolve the exported terminal IDs; every hole is computed deterministically.
const railColumns = Array.from({length:63}, (_,i)=>i).filter(i=>i>=2 && i<62 && (i-2)%6!==5);
export const breadboardContacts: Point[] = [
    ...[-80,-70,70,80].flatMap(y=>railColumns.map(i=>[-150+10*i,y] as Point)),
    ...Array.from({length:63}, (_,i)=>[-50,-40,-30,-20,-10,10,20,30,40,50].map(y=>[-150+10*i,y] as Point)).flat()
];

export function toWorld(part: DiagramPart, point: Point): Point {
    const [x,y] = point;
    const [u,v] = [ [x,y], [-y,x], [-x,-y], [y,-x] ][part.rotation % 4];
    return [part.x + u*part.scale, part.y + v*part.scale];
}
export function terminalPoint(ref: TerminalRef): Point {
    const part = diagramComponents.find(c=>c.id===ref.partId);
    if (!part) throw new Error('Unknown circuit component: '+ ref.partId);
    const contact = (part.id==='breadboard' ? breadboardContacts : part.pins)[ref.terminal];
    if (!contact) throw new Error('Unknown circuit terminal: '+ref.partId+' '+ref.terminal);
    return toWorld(part, contact);
}
export function wireRoute(wire: DiagramWire): Point[] {
    return [terminalPoint(wire.a), ...wire.points, terminalPoint(wire.b)];
}
