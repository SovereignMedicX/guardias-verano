// Build DOCX from output/reporte-final-equidad.md
// Run: node scripts/build_docx.js

const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, PageOrientation, LevelFormat,
  HeadingLevel, BorderStyle, WidthType, ShadingType, PageNumber, PageBreak,
  TabStopType, TabStopPosition,
} = require('docx');

const projectRoot = path.resolve(__dirname, '..');
const outPath = path.join(projectRoot, 'output', 'reporte-final-equidad.docx');

// --- Styling primitives ---
const COLOR_TEXT = '111111';
const COLOR_MUTED = '555555';
const COLOR_RULE = 'CCCCCC';
const COLOR_TABLE_HEAD = 'E8EEF4';
const FONT = 'Arial';

const border = { style: BorderStyle.SINGLE, size: 4, color: COLOR_RULE };
const cellBorders = { top: border, bottom: border, left: border, right: border };

// Page: US Letter, 1" margins → content width 9360 DXA
const PAGE_WIDTH = 12240;
const PAGE_HEIGHT = 15840;
const MARGIN = 1440;
const CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN; // 9360

// --- Helpers ---
function P(text, opts = {}) {
  return new Paragraph({
    spacing: { after: 120, line: 300 },
    alignment: AlignmentType.JUSTIFIED,
    ...opts,
    children: typeof text === 'string'
      ? [new TextRun({ text, font: FONT })]
      : text,
  });
}

function H1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 360, after: 180 },
    children: [new TextRun({ text, font: FONT, bold: true, size: 32, color: COLOR_TEXT })],
  });
}

function H2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    spacing: { before: 280, after: 140 },
    children: [new TextRun({ text, font: FONT, bold: true, size: 26, color: COLOR_TEXT })],
  });
}

function H3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    spacing: { before: 220, after: 120 },
    children: [new TextRun({ text, font: FONT, bold: true, size: 23, color: COLOR_TEXT })],
  });
}

function Meta(label, value) {
  return new Paragraph({
    spacing: { after: 40 },
    children: [
      new TextRun({ text: `${label}: `, font: FONT, bold: true }),
      new TextRun({ text: value, font: FONT }),
    ],
  });
}

function NumItem(runs, idx, ref = 'nums') {
  return new Paragraph({
    numbering: { reference: ref, level: 0 },
    spacing: { after: 100, line: 300 },
    alignment: AlignmentType.JUSTIFIED,
    children: runs,
  });
}

function Bullet(runs, ref = 'bullets') {
  return new Paragraph({
    numbering: { reference: ref, level: 0 },
    spacing: { after: 80, line: 300 },
    alignment: AlignmentType.JUSTIFIED,
    children: runs,
  });
}

function R(text, opts = {}) {
  return new TextRun({ text, font: FONT, ...opts });
}

function Code(text) {
  return new TextRun({ text, font: 'Consolas', size: 20 });
}

function Italic(text) {
  return new TextRun({ text, font: FONT, italics: true });
}

function Bold(text) {
  return new TextRun({ text, font: FONT, bold: true });
}

// --- Table builder ---
function buildTable({ columnWidths, header, rows }) {
  const total = columnWidths.reduce((a, b) => a + b, 0);
  const headRow = new TableRow({
    tableHeader: true,
    children: header.map((cell, i) => new TableCell({
      borders: cellBorders,
      width: { size: columnWidths[i], type: WidthType.DXA },
      shading: { fill: COLOR_TABLE_HEAD, type: ShadingType.CLEAR, color: 'auto' },
      margins: { top: 80, bottom: 80, left: 120, right: 120 },
      children: [new Paragraph({
        alignment: cell.align || AlignmentType.LEFT,
        children: [new TextRun({ text: cell.text, font: FONT, bold: true, size: 20 })],
      })],
    })),
  });
  const dataRows = rows.map(r => new TableRow({
    children: r.map((cell, i) => new TableCell({
      borders: cellBorders,
      width: { size: columnWidths[i], type: WidthType.DXA },
      margins: { top: 60, bottom: 60, left: 120, right: 120 },
      children: [new Paragraph({
        alignment: cell.align || AlignmentType.LEFT,
        children: [new TextRun({ text: cell.text, font: FONT, size: 20 })],
      })],
    })),
  }));
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths,
    rows: [headRow, ...dataRows],
  });
}

// --- Document content ---
const children = [];

// Title block
children.push(new Paragraph({
  spacing: { after: 80 },
  children: [new TextRun({ text: 'Cuadrante de guardias — verano 2026', font: FONT, bold: true, size: 40, color: COLOR_TEXT })],
}));
children.push(new Paragraph({
  spacing: { after: 200 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: '2E75B6', space: 4 } },
  children: [new TextRun({ text: 'Reporte justificativo de equidad', font: FONT, italics: true, color: COLOR_MUTED, size: 24 })],
}));

// Metadata
children.push(Meta('Periodo', '1 de julio a 30 de septiembre de 2026 (92 días)'));
children.push(Meta('Cobertura', '5 personas cada día'));
children.push(Meta('Pool', '42 personas (32 adjuntos + 10 aspirantes A1–A10)'));
children.push(Meta('Generado', '2026-05-19'));
children.push(new Paragraph({
  spacing: { after: 240 },
  children: [
    Bold('Reproducible: '),
    R('sí, con semilla fija ('),
    Code('random_seed=42'),
    R(' en '),
    Code('config.yaml'),
    R(').'),
  ],
}));

// ---- Para qué sirve este documento ----
children.push(H1('Para qué sirve este documento'));
children.push(P([
  R('Este reporte acompaña al cuadrante ('),
  Code('cuadrante-2026-05-19.xlsx'),
  R(') y explica cómo se ha construido y por qué cada uno tiene la carga que tiene. El cuadrante de guardias de verano siempre genera dudas legítimas — '),
  Italic('“¿por qué a mí me toca el 15 de agosto?”'),
  R(', '),
  Italic('“¿por qué tengo cuatro fines de semana y otros tres?”'),
  R(' — y esas preguntas merecen una respuesta verificable, no un argumento de autoridad.'),
]));
children.push(P('El cuadrante no se ha hecho a mano. Se ha resuelto con un solver matemático (CP-SAT, OR-Tools) que parte de los datos de vacaciones cerrados en el Excel del servicio, aplica las reglas duras (vacaciones, días comprometidos, gap obligatorio entre guardias, fecha de incorporación) y, dentro del espacio de soluciones factibles, busca la asignación con menor desigualdad de carga. Las decisiones humanas están en las reglas y en la función de equidad; el reparto concreto, no. Esto importa: si alguien tiene un fin de semana más, no es porque alguien lo haya decidido así, sino porque dentro de las restricciones declaradas no había forma de cuadrar las 460 plazas con un reparto más plano.'));

// ---- Reglas aplicadas ----
children.push(H1('Reglas aplicadas'));
children.push(P('Son las que el servicio aceptó como punto de partida y se han respetado:'));
children.push(NumItem([R('Cobertura exacta de 5 personas cada uno de los 92 días. Verificado: 92/92 días con cobertura 5.')]));
children.push(NumItem([R('Vacaciones respetadas en cada uno de sus periodos, incluyendo a las personas con dos periodos declarados: Clara Campillo, Sandra Verdeguer, Amparo Belltall, Pedro Canales, Pedro José Martínez y Raquel Sanchís.')]));
children.push(NumItem([R('Días comprometidos puntuales: Verónica Planelles fuera el 11 y 12 de julio; Marisol Echeverri fuera del 1 al 6 de septiembre.')]));
children.push(NumItem([R('Fechas de incorporación: A9 (Jorge) disponible desde el 1 de julio; A10 (Laura) desde el 1 de agosto.')]));
children.push(NumItem([
  R('Gap mínimo: si una persona hace guardia el día '),
  Italic('D'),
  R(', no se le asigna el día '),
  Italic('D+1'),
  R('. Verificado: 0 violaciones en el cuadrante final.'),
]));
children.push(NumItem([
  R('Elena Díaz: la celda del Excel dice '),
  Italic('“GUARDIAS SOLO EN JULIO”'),
  R(', y se ha interpretado como disponibilidad solo en julio. Esa interpretación se puede revertir con un cambio en '),
  Code('overrides.yaml'),
  R(' si la lectura correcta era otra.'),
]));
children.push(P('Los datos fuera de la ventana de planificación (octubre) se han ignorado por decisión expresa del servicio: Carlos Docampo (NO 1, 2, 5-oct), Berruga (1-15 oct) y A8 (1-15 oct) entran al pool en igualdad de condiciones para los 92 días.'));

// ---- Función objetivo ----
children.push(H1('Función objetivo: por qué hablamos de “equidad” en este orden'));
children.push(P([
  R('Antes de resolver, hubo que decidir qué significa '),
  Italic('justo'),
  R('. Hay tres dimensiones que duelen distinto y no son intercambiables, por lo que se han ordenado lexicográficamente: primero se nivela una, después la siguiente, después la última, sin que la inferior pueda empeorar lo ya conseguido.'),
]));
children.push(NumItem([R('Fines de semana (lo que más pesa subjetivamente).')], 0, 'nums2'));
children.push(NumItem([R('Festivos (siguiente en peso emocional y normativo).')], 0, 'nums2'));
children.push(NumItem([R('Total de guardias ajustado a disponibilidad (carga acumulada).')], 0, 'nums2'));
children.push(P([
  R('El solver no agrega estos tres ejes en una suma ponderada arbitraria. Esa opción está disponible en el código, pero se descartó porque siempre genera la sospecha legítima de que los pesos están ajustados para favorecer a alguien. El orden lexicográfico es transparente: primero se minimiza el '),
  Italic('spread'),
  R(' (máximo − mínimo) de fines de semana entre todas las personas; con ese valor fijado, se minimiza el '),
  Italic('spread'),
  R(' de festivos; con los dos fijados, se minimiza el '),
  Italic('spread'),
  R(' total. Cualquier solución alternativa que mejore una métrica inferior tendría que empeorar una superior, y eso el solver no lo permite.'),
]));

// ---- Resultado ----
children.push(H1('Resultado'));
children.push(H2('Resumen estadístico'));

children.push(buildTable({
  columnWidths: [2960, 800, 800, 1000, 1000, 1400, 1400],
  header: [
    { text: 'Métrica' },
    { text: 'Mín', align: AlignmentType.RIGHT },
    { text: 'Máx', align: AlignmentType.RIGHT },
    { text: 'Spread', align: AlignmentType.RIGHT },
    { text: 'Media', align: AlignmentType.RIGHT },
    { text: 'Desv. típica', align: AlignmentType.RIGHT },
    { text: 'Gini', align: AlignmentType.RIGHT },
  ],
  rows: [
    [
      { text: 'Total guardias por persona' },
      { text: '10', align: AlignmentType.RIGHT },
      { text: '11', align: AlignmentType.RIGHT },
      { text: '1', align: AlignmentType.RIGHT },
      { text: '10.95', align: AlignmentType.RIGHT },
      { text: '0.21', align: AlignmentType.RIGHT },
      { text: '0.004', align: AlignmentType.RIGHT },
    ],
    [
      { text: 'Fines de semana por persona' },
      { text: '3', align: AlignmentType.RIGHT },
      { text: '4', align: AlignmentType.RIGHT },
      { text: '1', align: AlignmentType.RIGHT },
      { text: '3.10', align: AlignmentType.RIGHT },
      { text: '0.29', align: AlignmentType.RIGHT },
      { text: '0.028', align: AlignmentType.RIGHT },
    ],
    [
      { text: 'Festivos por persona' },
      { text: '0', align: AlignmentType.RIGHT },
      { text: '1', align: AlignmentType.RIGHT },
      { text: '1', align: AlignmentType.RIGHT },
      { text: '0.12', align: AlignmentType.RIGHT },
      { text: '—', align: AlignmentType.RIGHT },
      { text: '—', align: AlignmentType.RIGHT },
    ],
  ],
}));

children.push(P([
  R('El coeficiente de Gini mide la desigualdad de una distribución: vale 0 cuando el reparto es perfectamente igual y 1 cuando un solo individuo lo concentra todo. Aquí da 0.004 para el total de guardias y 0.028 para fines de semana. Para ponerlo en escala: con un '),
  Italic('spread'),
  R(' máximo-mínimo de 1 en las tres métricas y 40 de las 42 personas con la misma carga total, el cuadrante está tan plano como permite el problema con las vacaciones declaradas.'),
], { spacing: { before: 160, after: 120, line: 300 } }));

children.push(H2('Distribución concreta'));
children.push(Bullet([R('40 personas tienen 11 guardias. 2 personas tienen 10: Paula Pérez y Elena Díaz. En ambos casos la razón es aritmética, no preferencial. Paula tiene 31 días bloqueados por vacaciones (todo agosto), y Elena solo está disponible en julio. El solver les habría asignado una guardia adicional si el gap obligatorio y la cobertura diaria de los otros candidatos compatibles lo hubiesen permitido. No lo permitían.')]));
children.push(Bullet([
  R('38 personas tienen 3 fines de semana. 4 personas tienen 4: Valentín Arana, María Fernández, Alejandro Madrid y Javier Tévar. En total hay 26 días de fin de semana × 5 plazas = 130 plazas de fin de semana a repartir entre 42 personas: 130 / 42 ≈ 3.10. El '),
  Italic('spread'),
  R(' mínimo posible aquí es 1, y el cuadrante lo alcanza.'),
]));
children.push(Bullet([R('El único festivo en ventana es el 15-ago (sábado), Asunción de la Virgen, verificado contra BOE-A-2025-21667 y Decreto 100/2025 DOGV. Lo cubren 5 personas: Valentín Arana, Eva Álvarez, María Fernández, Daniel Martínez y A4.')]));

children.push(H2('Las cuatro personas con 4 fines de semana'));
children.push(P('Esta es la asimetría real del cuadrante y conviene explicarla. Las cuatro personas que hacen un fin de semana más comparten un patrón: vacaciones que cortan en el límite del fin de semana, o disponibilidad reducida que, en combinación con el gap obligatorio, hace que su densidad de fines de semana sea estructuralmente mayor. Cuando agosto entero se vacía (la mayor parte de la plantilla está de vacaciones), los fines de semana de agosto recaen sobre el subconjunto disponible. El solver reparte esa carga, pero no puede repartirla entre quienes no están. Que sean exactamente cuatro y no más, y que la diferencia sea de 1 fin de semana y no de 2, es el límite matemático del problema con las vacaciones declaradas; no una elección discrecional.'));

children.push(H2('Distribución por mes'));
children.push(buildTable({
  columnWidths: [1800, 1400, 2800, 3360],
  header: [
    { text: 'Mes' },
    { text: 'Días', align: AlignmentType.RIGHT },
    { text: 'Personas-día asignadas', align: AlignmentType.RIGHT },
    { text: 'Personas disponibles/día (promedio)', align: AlignmentType.RIGHT },
  ],
  rows: [
    [{ text: 'Julio' }, { text: '31', align: AlignmentType.RIGHT }, { text: '155', align: AlignmentType.RIGHT }, { text: '35.5', align: AlignmentType.RIGHT }],
    [{ text: 'Agosto' }, { text: '31', align: AlignmentType.RIGHT }, { text: '155', align: AlignmentType.RIGHT }, { text: '25.5', align: AlignmentType.RIGHT }],
    [{ text: 'Septiembre' }, { text: '30', align: AlignmentType.RIGHT }, { text: '150', align: AlignmentType.RIGHT }, { text: '28.8', align: AlignmentType.RIGHT }],
  ],
}));
children.push(P([
  R('Agosto es el cuello de botella del problema: el día medio de agosto solo tiene 25.5 personas elegibles para 5 plazas con gap obligatorio. La holgura existe, pero es la mitad que en julio. Por eso cualquier override puntual aplicado a un día de agosto tiene más probabilidad de generar un '),
  Italic('forbid'),
  R(' en cascada que el mismo override en julio o septiembre. Conviene tenerlo en cuenta si surgen peticiones de ajuste tardías.'),
], { spacing: { before: 160, after: 120, line: 300 } }));

// ---- Cobertura agregada ----
children.push(H1('Cobertura agregada del problema'));
children.push(Bullet([R('Demanda total: 460 persona-días (92 días × 5 personas).')]));
children.push(Bullet([R('Oferta total disponible: 2 753 persona-días, suma de la disponibilidad real de cada persona descontando vacaciones, días comprometidos y fechas de incorporación.')]));
children.push(Bullet([R('Holgura: 2 293 persona-días.')]));
children.push(P('La holgura agregada es alta, pero está distribuida desigualmente en el tiempo: alta en julio, mínima en agosto. El reparto plano del resultado final es lo que el solver consigue forzando equidad dentro de esa irregularidad temporal.'));

// ---- Overrides ----
children.push(H1('Overrides aplicados'));
children.push(P([
  R('Ninguno en esta versión del cuadrante. El archivo '),
  Code('overrides.yaml'),
  R(' está vacío: el resultado es la solución óptima limpia del solver con los datos del Excel original, sin pins ni forbids manuales. Si tras la revisión del servicio surgen peticiones de cambio puntuales, se aplicarán como overrides documentados en ese archivo y se regenerará el cuadrante con el delta de equidad explicitado en cada iteración.'),
]));

// ---- Cómo leer ----
children.push(H1('Cómo leer el cuadrante'));
children.push(P([
  R('El archivo '),
  Code('cuadrante-2026-05-19.xlsx'),
  R(' es la fuente operativa. Una hoja, una fila por día, columnas Fecha, Día (Lun, Mar, Mié, ...), G1 a G5 con las cinco personas asignadas, y una columna Tipo que marca '),
  Code('FdS'),
  R(' para sábados y domingos y '),
  Code('Festivo'),
  R(' para el 15-ago.'),
]));
children.push(P([
  R('El CSV '),
  Code('cuadrante-por-persona-2026-05-19.csv'),
  R(' contiene la misma información transpuesta (una fila por persona, una columna por fecha, valores 0/1) para quien quiera auditar a mano una persona concreta o calcular sus propias estadísticas. Y '),
  Code('reporte-equidad.md'),
  R(' es el desglose por persona en bruto: total, fines de semana, festivos, días disponibles, ratio.'),
]));

// ---- Reproducibilidad ----
children.push(H1('Reproducibilidad y trazabilidad'));
children.push(P('Todo el cuadrante se puede regenerar idéntico desde el repositorio:'));
children.push(new Paragraph({
  spacing: { before: 80, after: 160 },
  shading: { fill: 'F4F4F4', type: ShadingType.CLEAR, color: 'auto' },
  children: [
    new TextRun({ text: 'cd ~/Projects/tools/guardias-verano', font: 'Consolas', size: 20 }),
    new TextRun({ text: '', break: 1 }),
    new TextRun({ text: 'uv run python3 -m src.solve', font: 'Consolas', size: 20 }),
  ],
}));
children.push(P([
  R('La semilla está fijada en '),
  Code('config.yaml'),
  R(' ('),
  Code('random_seed: 42'),
  R('), la ventana es estática (1-jul a 30-sep 2026), los pesos por defecto son lexicográficos puros, y los datos de entrada ('),
  Code('input/VACACIONES 2026 PARA GUARDIAS.xlsx'),
  R(') no se modifican: cualquier corrección sobre los datos pasa por '),
  Code('overrides.yaml'),
  R(', no por editar el Excel. El solver resuelve el problema completo en menos de un segundo. La suite de tests (83/83 en verde) verifica las cinco reglas duras y el comportamiento del modelo en casos límite.'),
]));

// ---- Limitaciones ----
children.push(H1('Limitaciones conocidas'));
children.push(P('Tres cosas que el servicio debe saber antes de firmar este cuadrante:'));
children.push(NumItem([
  R('El cuadrante optimiza equidad, no preferencias positivas. Si alguien preferiría hacer guardia un sábado concreto por compromiso familiar y no se le ha asignado, eso es un override pendiente; el solver no lee preferencias positivas, solo las prohibiciones declaradas en el Excel y los pins/forbids del '),
  Code('overrides.yaml'),
  R('.'),
], 0, 'nums3'));
children.push(NumItem([
  R('El único festivo modelado es el 15-ago. Si el servicio considera festivo a efectos de guardia algún otro día dentro de la ventana (por ejemplo, festivo local del centro o compensaciones laborales internas no recogidas en DOGV), no está reflejado en la métrica de festivos. Verificar antes de firmar.'),
], 0, 'nums3'));
children.push(NumItem([
  R('La interpretación de '),
  Italic('“GUARDIAS SOLO EN JULIO”'),
  R(' de Elena Díaz es una asunción, no una confirmación. Si la lectura correcta era otra, el cuadrante actual tendría que regenerarse; el cambio se hace en una sola línea de la fuente y el solver vuelve a resolver en menos de un segundo.'),
], 0, 'nums3'));

// ---- Footer note ----
children.push(new Paragraph({
  spacing: { before: 360, after: 60 },
  border: { top: { style: BorderStyle.SINGLE, size: 6, color: COLOR_RULE, space: 6 } },
  children: [new TextRun({ text: '', font: FONT })],
}));
children.push(new Paragraph({
  spacing: { after: 60, line: 280 },
  alignment: AlignmentType.JUSTIFIED,
  children: [
    new TextRun({
      text: 'Cuadrante generado con solver CP-SAT (OR-Tools) sobre 92 días, 42 personas y 460 plazas, función objetivo lexicográfica sobre spread de fines de semana, festivos y total ajustado. La suite de 83 tests automatizados verifica las reglas duras y el comportamiento del modelo en casos límite.',
      font: FONT, italics: true, color: COLOR_MUTED, size: 20,
    }),
  ],
}));

// --- Build document ---
const doc = new Document({
  creator: 'José Daniel Romero',
  title: 'Cuadrante de guardias — verano 2026 — Reporte justificativo',
  description: 'Reporte de equidad para el cuadrante de guardias verano 2026',
  styles: {
    default: {
      document: { run: { font: FONT, size: 22, color: COLOR_TEXT } },
    },
    paragraphStyles: [
      {
        id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 32, bold: true, font: FONT, color: COLOR_TEXT },
        paragraph: { spacing: { before: 360, after: 180 }, outlineLevel: 0 },
      },
      {
        id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 26, bold: true, font: FONT, color: COLOR_TEXT },
        paragraph: { spacing: { before: 280, after: 140 }, outlineLevel: 1 },
      },
      {
        id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { size: 23, bold: true, font: FONT, color: COLOR_TEXT },
        paragraph: { spacing: { before: 220, after: 120 }, outlineLevel: 2 },
      },
    ],
  },
  numbering: {
    config: [
      {
        reference: 'bullets',
        levels: [{
          level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
      {
        reference: 'nums',
        levels: [{
          level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
      {
        reference: 'nums2',
        levels: [{
          level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
      {
        reference: 'nums3',
        levels: [{
          level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: PAGE_WIDTH, height: PAGE_HEIGHT },
        margin: { top: MARGIN, right: MARGIN, bottom: MARGIN, left: MARGIN },
      },
    },
    headers: {
      default: new Header({
        children: [new Paragraph({
          spacing: { after: 0 },
          tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_WIDTH }],
          children: [
            new TextRun({ text: 'Cuadrante de guardias — verano 2026', font: FONT, size: 18, color: COLOR_MUTED }),
            new TextRun({ text: '\t' }),
            new TextRun({ text: 'Reporte justificativo de equidad', font: FONT, italics: true, size: 18, color: COLOR_MUTED }),
          ],
        })],
      }),
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: 'Página ', font: FONT, size: 18, color: COLOR_MUTED }),
            new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18, color: COLOR_MUTED }),
            new TextRun({ text: ' de ', font: FONT, size: 18, color: COLOR_MUTED }),
            new TextRun({ children: [PageNumber.TOTAL_PAGES], font: FONT, size: 18, color: COLOR_MUTED }),
          ],
        })],
      }),
    },
    children,
  }],
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync(outPath, buffer);
  console.log(`Wrote ${outPath} (${buffer.length} bytes)`);
});
