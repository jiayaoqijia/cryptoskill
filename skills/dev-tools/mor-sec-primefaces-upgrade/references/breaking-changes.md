# PrimeFaces breaking changes, 3.x → 17 (per hop)

Source of truth: the official per-hop migration guides (`docs/migrationguide/*.md`, link labels like `[g8]` resolve at the bottom). Read the full guide for the hop you are on; this file is the condensed, grep-able checklist. Status Dec 2026: 16.0.4 is the newest GA, 17.0.0-M1 is a milestone only.

Conventions:
- `[UI]` = visible change (markup, CSS class, theme, default, layout, animation). Every `[UI]` hit needs a planned compensation (CSS, attribute that restores the old default, or a signed-off visual diff).
- `grep:` = Python regex, applied per line. Tags often span lines, so `<p:x\b[^>]*attr=` only matches single-line tags; re-check multi-line tags by hand. The same regexes live in `scripts/patterns.json`.
- "dep" = deprecated (still works); "rem" = removed.

## Contents

1. [Restoring the old look and behaviour](#restoring-the-old-look-and-behaviour)
2. [3.x → 4.0](#3x--40) (includes 3.3, 3.4, 3.5 items)
3. [4.0 → 5.0](#40--50)
4. [5.x → 6.0](#5x--60)
5. [6.0 → 6.1](#60--61)
6. [6.1 → 6.2](#61--62)
7. [6.2 → 7.0](#62--70)
8. [7.0 → 8.0](#70--80)
9. [8.0 → 10.0](#80--100)
10. [10 → 11](#10--11)
11. [11 → 12](#11--12)
12. [12 → 13](#12--13)
13. [13 → 14](#13--14)
14. [14 → 15](#14--15)
15. [15 → 16](#15--16) (includes the javax → jakarta platform items)
16. [16 → 17 PROVISIONAL](#16--17-provisional--milestone-only)
17. [Guide links](#guide-links)

## Restoring the old look and behaviour

Default changes, and what brings the legacy behaviour back. "No known switch" = the guides give no attribute or param; compensate with CSS, or record an accepted diff.

| Ver | Change | Restore | Src |
|---|---|---|---|
| 3.4 | `partialSubmit` defaults to false | Context param `primefaces.SUBMIT` (global) or `partialSubmit` per component | [g3.4] |
| 3.4 | `p:overlayPanel` opens on click, was mousedown | `showEvent="mousedown"` | [g3.4] |
| 5.0 | DataTable uses `table-layout:fixed` | CSS `.ui-datatable table{table-layout:auto}` (inference, verify) | [g5] |
| 5.0 | `p:scrollPanel` reimplemented, "UI slightly different" | No known switch; CSS | [g5] |
| 6.0 | DataTable skips child processing on paging etc. | `skipChildren="false"` on the `p:ajax` | [g6] |
| 7.0 | `url`/`href` no longer prefixed with context path | Use `outcome`, or prefix `#{request.contextPath}` | [g7] |
| 8.0 | `p:inputNumber` `decimalPlaces` default 2, `emptyValue` default `focus`, `symbolPosition` default `p` | Set the attributes explicitly to the old values | [g8] |
| 8.0 | `p:watermark` is a native `placeholder` | No switch; style with `::placeholder` | [g8] |
| 8.0 | Calendar/DatePicker without typed binding return `LocalDate` | `<f:convertDateTime type="date"/>` to get `java.util.Date` | [g8] |
| 10.0 | `aristo` and `omega` removed, default theme `saga` | No switch. Option A: ship the old theme CSS as a custom theme: copy `META-INF/resources/primefaces-aristo/` (theme.css + images) out of the last jar that had it (8.0) into your own jar/webapp and keep `primefaces.THEME=aristo` (inference, verify; stops rendering correctly at 15.0, see below). Option B: move to `saga`(-blue) and add an app CSS layer that reproduces fonts, colours, paddings; budget it as the main visual-diff item | [g10] |
| 10.0 | jQuery animations → CSS; `showEffect`/`hideEffect` removed from many components | No known switch; accept or emulate with CSS transitions | [g10] |
| 10.0 | DataTable/TreeTable `sortMode` default `multiple`, `allowUnsorting` default false | `sortMode="single"` | [g10] |
| 10.0 | Bar chart `offset` no longer true | Set `offset` true in the chart options | [g10] |
| 10.0 | `p:slider` default range `min` | Set `range` explicitly | [g10] |
| 11.0 | FontAwesome no longer bundled | Self-host FontAwesome 4.7 CSS + fonts, include with `h:outputStylesheet`; drop `primefaces.FONT_AWESOME` | [g11] |
| 11.0 | `p:dialog` `responsive="true"` by default | `responsive="false"` | [g11] |
| 11.0 | `DefaultMenuItem` `global="true"` by default | `.global(false)` / `global="false"` where ajax status must not show | [g11] |
| 11.0 | Avatar drops `mix-blend-mode: difference` | CSS on `.ui-avatar` | [g11] |
| 11.0 | `ui-datascroller-loader` text no longer centred | CSS `text-align:center` | [g11] |
| 11/12 | PrimeFlex 2 → 3 (different class names) | PF2 and PF3 can coexist; keep including PrimeFlex 2 CSS, or run `primefaces-cli` PF2→PF3 and visually check | [g11], [g12] |
| 12.0 | `p:captcha` `theme` default `auto` | `theme="light"` | [g12] |
| 12.0 | TextEditor theme-aware; legacy/no theme needs CSS variables | Define the CSS vars from issue #8064 | [g12] |
| 12.0 | Tree state classes moved from label to content | Retarget CSS from `.ui-treenode-label.ui-state-*` to the content element | [g12] |
| 13.0 | Open Sans font removed from jar | Self-host Open Sans with `@font-face` if the theme/app used it | [g13] |
| 13.0 | `p:panelGrid` default `layout="grid"` (columns must divide 12) | `layout="tabular" columns="0"` (deprecated legacy) | [g13] |
| 13.0 | `p:menu` now honours `p:submenu expanded` (default false) | `expanded="true"` on submenus that were open | [g13] |
| 13.0 | `p:confirm` lost its default icon | Set `icon` explicitly | [g13] |
| 13.0 | SelectOneMenu `autoWidth` default `auto` (skips width calc inside `ui-fluid`) | `autoWidth="true"`/`"false"` explicitly | [g13] |
| 13.0 | `p:chips` `separator` default null | Set `separator` explicitly | [g13] |
| 13.0 | ColorPicker value includes `#` | HexColorConverter that strips `#` | [g13] |
| 13.0 | ChartOptions `responsive`/`maintainAspectRatio` on | `ChartOptions#setMaintainAspectRatio(false)` | [g13] |
| 14.0 | `primefaces.CLIENT_SIDE_LOCALISATION` default true | Set the context param to `false` | [g14] |
| 14.0 | `prefers-reduced-motion: reduce` disables all animations | No known switch (honours OS setting) | [g14] |
| 14.0 | Tooltip `showDelay` 150 → 400 ms | `showDelay="150"` | [g14] |
| 14.0 | DataTable `cellNavigation` default true | `cellNavigation="false"` | [g14] |
| 14.0 | Simple FileUpload `auto=true` hides filename | `displayFilename="true"` | [g14] |
| 14.0 | File-validation errors not shown without explicit `<p:message>` | Add `<p:message for=...>` (`showDetails="true"`) | [g14] |
| 15.0 | Legacy ThemeRoller themes (incl. a shipped aristo copy) "will not render correctly" | No switch. Move to a supported theme + app CSS layer | [g15] |
| 15.0 | Non-saga themes moved out of `primefaces.jar` | Add `org.primefaces:primefaces-themes` (same version) | [g15] |
| 15.0 | `saga`/`arya`/`vela` renamed `*-blue` (old names only work in 15) | Set `saga-blue` etc. | [g15] |
| 15.0 | Paginator renders `button` not `a` | Retarget CSS/JS from `a` to `button` | [g15] |
| 15.0 | Empty menu/toolbar containers not rendered | No switch; fix layouts that relied on the empty div | [g15] |
| 15.0 | ProgressBar label inside the value div | CSS | [g15] |
| 15.0 | AutoComplete `emptyMessage` reinstated, default "No records found." | `emptyMessage=""` if the old UI showed nothing | [g15] |
| 15.0 | Barcode `magnification` default 2.0 | Set `magnification` | [g15] |
| 16.0 | `paginatorPosition` default `both` → `bottom` (DataTable, DataView, DataGrid, DataList, TreeTable) | `paginatorPosition="both"` (top facets only render with a top paginator) | [g16] |
| 16.0 | `p:graphicImage` `cache` default false | `cache="true"` | [g16] |
| 16.0 | Dialog: `style`/`styleClass` apply to the full-viewport layer | Move sizing to `boxStyle`/`boxStyleClass` (16.0.2+), `contentStyle(Class)`, or `width`/`height` | [g16] |
| 16.0 | PrimeFlex 4: `--red-500` → `--p-red-500` | Rename the variables in app CSS | [g16] |
| 16.0 | SelectOneButton text is `label.ui-button-text` | Retarget `span.ui-button-text`; style focus via `.ui-state-focus` | [g16] |
| 17.0 | Default `color-scheme: light dark` follows OS | `:root{color-scheme:light}` | [g17] |
| 17.0 | Token themes set no font (aura, lara, nora, metal) | `body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}` (old saga/nova font) | [g17] |
| 17.0 | Loading bar + row fade after 250 ms on DataTable/TreeTable/DataView | `.p-datatable.p-state-loading{&::before{content:none}.p-datatable-data{opacity:1}}` (TreeTable/DataView analogues) | [g17] |
| 17.0 | `ui-*` → `p-*`, `ui-shadow`/`ui-corner-*`/`ui-helper-*` gone, jQuery UI icon classes gone | No switch; rewrite selectors, use tokens | [g17] |
| 17.0 | Effects use Web Animations; `fade` without `mode` now toggles | Set `mode` explicitly | [g17] |

Notes:
- `primefaces.THEME` bound to EL (`#{prefs.theme}`) hides theme names from grep; check the bean too.
- Premium templates (Poseidon, Ultima, ...) must be upgraded in lockstep with the PF version (#4900); 17 has its own templates guide [g17t].

## 3.x → 4.0

- `[UI]` 3.3: tiered/sliding menus split out of `p:menu type=` → use `p:tieredMenu` / `p:slideMenu`. grep: `<p:menu\b[^>]*\btype=` [g3.3]
- 3.3: `p:menu position` → boolean `overlay`. grep: `<p:menu\b[^>]*\bposition=` [g3.3]
- 3.3: Calendar `readOnlyInpuText` → `readOnlyInput`. grep: `readOnlyInpuText` [g3.3]
- `[UI]` 3.3: scrollable DataTable column width via `width` attribute, not `style`. grep: `scrollable="true"` [g3.3]
- 3.4: `partialSubmit` default false (`primefaces.SUBMIT`). [g3.4]
- 3.4: DataTable filtering needs `filteredValue` bound to a bean list. grep: `<p:dataTable\b` + `filterBy=` [g3.4]
- 3.4: right-click no longer fires `rowSelect` → `p:ajax event="contextMenu"`. `clearFilters()` now ajax. [g3.4]
- 3.4: DataExporter `excludeColumns` → `p:column exportable="false"`. grep: `excludeColumns=` [g3.4]
- 3.4: SelectOneMenu `effectDuration` → `effectSpeed`; SelectCheckboxMenu `height` → `scrollHeight`. grep: `effectDuration=` [g3.4]
- `[UI]` 3.4: OverlayPanel default show event mousedown → click; restore `showEvent="mousedown"`. grep: `<p:overlayPanel\b` [g3.4]
- `[UI]` 3.4: Tree DOM reimplemented → re-check tree CSS. [g3.4]
- 3.5: `p:sheet` removed → editable `p:dataTable`. grep: `<p:sheet\b` [g3.5]
- 3.5: `DateSelectEvent`, `ScheduleDateSelectEvent`, `ScheduleEntrySelectEvent` removed → `SelectEvent`. grep: `\b(Schedule)?(DateSelectEvent|EntrySelectEvent)\b` [g3.5]
- 3.5: `SortEvent`/`ColumnResizeEvent` carry `UIColumn`, not `Column`. [g3.5]
- `[UI]` 3.5: `ui-dt-c`/`ui-tt-c` cell divs no longer rendered; galleria reimplemented. grep: `ui-(dt|tt)-c\b` [g3.5]
- 4.0: MenuModel rewritten, not backward compatible → rebuild with `DefaultMenuModel`/`DefaultMenuItem`/`DefaultSubMenu`. grep: `import org\.primefaces\.component\.(menuitem\.MenuItem|submenu\.Submenu)` [g4]
- 4.0: FileUpload reimplemented; `showButtons` removed. grep: `showButtons=` [g4]
- 4.0: AutoComplete `process/global/onstart/oncomplete` removed → `<p:ajax event="query" ...>`. grep: `<p:autoComplete\b[^>]*\b(process|global|onstart|oncomplete)=` [g4]
- 4.0: `disabledSelection` moved from column to DataTable (renamed again in 14). [g4]
- 4.0: `PF('x')` becomes the preferred widget access (mandatory in 5.0). [g4]

## 4.0 → 5.0

- Widgets must be accessed via `PF('name')`; bare `name.show()` only works with `primefaces.LEGACY_WIDGET_NAMESPACE=true`, which is deleted in 15.0. Convert now. grep (best effort): bare `ident.show(`/`.hide(`/`.filter(` etc. in `on*=` attributes and JS [g5]
- Per-type jqPlot chart tags deprecated → generic `p:chart` (itself removed in 13). Skip the middle step: go to the per-type Chart.js tags (`p:lineChart`, `p:barChart`, … with `org.primefaces.model.charts.*`) when the target is 13.x, or to the `<p:chart>` JSON/XDEV form only when the target is 14+ (13 doesn't have it). [g5]
- `sortBy`/`filterBy` field names deprecated → EL (`sortBy="#{u.name}"`). grep: `\b(sortBy|filterBy)="(?!#)` [g5]
- `frozenRows` takes an integer. grep: `frozenRows=` [g5]
- LazyDataModel filters `Map<String,String>` → `Map<String,Object>` (rewritten again in 8/10). grep: `Map<String,\s*String>\s+filters` [g5]
- Dialog `appendToBody` removed → `appendTo="@(body)"` (OverlayPanel follows in 7.0). grep: `appendToBody\s*=` [g5]
- Watermark `forElement` → `for="@(selector)"`. grep: `forElement=` [g5]
- `[UI]` DataTable `table-layout:fixed`. Restore: see table. [g5]
- Push reimplemented; `PushContext` deprecated → `EventBus` (all removed in 7.0). [g5]
- `[UI]` ScrollPanel reimplemented. grep: `<p:scrollPanel\b` [g5]

## 5.x → 6.0

- Manual `primefaces.js` include → `core.js` + `components.js` (also `@ResourceDependency` in custom/premium-layout MenuRenderers). grep: `primefaces\.js` [g6]
- PrimeFaces Extensions components moved in: InputNumber, Timeline, Knob, KeyFilter, ImportConstants, ImportEnum → `p:` tags; `ImportConstants className` → `type`. grep: `<pe:(inputNumber|timeline|knob|keyFilter|importConstants|importEnum)\b` [g6]
- Search expressions skip unrendered components (`VISIT_UNRENDERED` to opt in). [g6]
- `last` facet only in `h:head`. grep: `<f:facet name="last"` [g6]
- Components created in Java must use `Application#createComponent(TYPE)`, not `new X()`. grep: `=\s*new\s+(InputText|CommandButton|CommandLink|OutputLabel|SelectOneMenu|Calendar|DatePicker|ColorPicker|Panel|Dialog|DataTable|Column|OutputPanel)\(\)` [g6]
- DataTable skips child processing on paging etc. → `skipChildren="false"` on `p:ajax` if needed. [g6]
- GMap `LatLngBounds` SW/NE were swapped → swap constructor args. grep: `new LatLngBounds\(` [g6]
- `p:contextMenu` must come AFTER its target in the XHTML. grep: `<p:contextMenu\b` [g6]
- CommandButton `onclick` not rendered when disabled. [g6]
- Captcha API → v2 (new keys). grep: `<p:captcha\b` [g6]

## 6.0 → 6.1

- Search expressions `@next/@previous/@child` skip plain HTML. grep: `@(next|previous|child)\b` [g6.1]
- `p:outputLabel` targeting a composite needs `cc:editableValueHolder` in the composite, else NPE. [g6.1]
- `DefaultTreeNode` equals/hashCode include rowKey; review TreeNodes in Sets/Maps. [g6.1]

## 6.1 → 6.2

- jQuery 3.x: escaping `:` in PF selectors needs 1 backslash, not 2. grep: `\\\\:` in XHTML. Also jQuery 3 removed `.size()`, `.andSelf()`, `.load/.unload/.error` event shorthands (upstream jQuery, not in guide). grep: `\.(size|andSelf)\(\)` [g6.2]
- JS variable scoping may change (issue 13661); review globals. [g6.2]
- ROME → `com.rometools`. grep: `com\.sun\.syndication` [g6.2]
- OutputLabel `indicateRequired="true"` → `auto` or remove. grep: `indicateRequired="true"` [g6.2]
- OutputPanel `delay`/`global` removed → `<p:ajax event="load" delay=".." global=".."/>`. grep: `<p:outputPanel\b[^>]*\b(delay|global)=` [g6.2]
- SelectOneMenu custom content (`p:column`) + POJOs: "Choose..." item must be `itemValue="#{null}"`, not `""`. grep: `<f:selectItem\b[^>]*itemValue=""` [g6.2]
- DataExporter needs POI ≥ 3.17 (≥ 4.1.1 from 8.0). [g6.2]
- dep: `autoUpdate` attr (rem 7.0), `p:component()`/`p:widgetVar()` EL (rem 8.0), `RequestContext` (rem 7.0). [g6.2]

## 6.2 → 7.0

- Push removed → `f:websocket` (JSF 2.3) or OmniFaces `o:socket`. Remove `p:socket`, `org.primefaces.push.*`, `@PushEndpoint`, `EventBus`, Atmosphere deps and `PushServlet`. grep: `<p:socket\b`, `org\.primefaces\.push`, `PushServlet|atmosphere` [g7]
- PrimeFaces Mobile (`pm:`) removed → responsive `p:` components. grep: `<pm:|xmlns:pm=` [g7]
- `RequestContext` → `PrimeFaces.current()` (`execute`→`executeScript`, `update`→`ajax().update`, `addCallbackParam`→`ajax().addCallbackParam`, `showMessageInDialog`→`dialog().showMessageDynamic`; mapping from javadoc, verify). grep: `org\.primefaces\.context\.RequestContext|RequestContext\.getCurrentInstance\(` [g7]
- `autoUpdate` attribute (outputPanel, fragment, messages, growl) removed → child `<p:autoUpdate/>`. grep: `\bautoUpdate\s*=` [g7]
- OverlayPanel `appendToBody` removed → `appendTo="@(body)"`. [g7]
- Button/Link/MenuItem `url`/`href` no longer prefixed with context path → `outcome=` or `#{request.contextPath}`. grep: `\b(url|href)="/(?!/)` on `p:` buttons/links/menuitems [g7]
- `rowsPerPageTemplate` `*` → `{ShowAll|'*'}`. grep: `rowsPerPageTemplate="[^"]*\*` [g7]
- InputMask `mask` is required. grep: `<p:inputMask\b` [g7]

## 7.0 → 8.0

- Java 8 minimum. [g8]
- `[UI]` Button `image` attribute removed → `icon`. grep: `<p:(commandButton|button)\b[^>]*\bimage=` [g8]
- EL `p:component('id')` → `p:resolveFirstComponentWithId('id', view).clientId`; `p:widgetVar('id')` → `p:resolveWidgetVar('id', view)`. grep: `p:(component|widgetVar)\(` [g8]
- TextEditor sanitizes HTML by default and needs OWASP java-html-sanitizer on the classpath. Keep `secure="true"` and add the sanitizer; never set `secure="false"` to dodge a sanitizer CVE (SKILL.md Step 6). grep: `<p:textEditor\b` [g8]
- InputMask validates mask server-side; custom `$.mask.definitions` need `validateMask="false"`. grep: `\$\.mask\.definitions` [g8]
- `[UI]` Watermark reimplemented as `placeholder`; `PrimeFaces.cleanWatermarks()`/`showWatermarks()` removed. grep: `PrimeFaces\.(cleanWatermarks|showWatermarks)\(` [g8]
- `org.primefaces.json` → `org.primefaces.shaded.json`. grep: `org\.primefaces\.json\.` [g8]
- Events (`SelectEvent`, `UnselectEvent`, `RowEditEvent`, ...) are generic; add type params. [g8]
- `[UI]` ImageCropper: JCrop → Cropper.js. grep: `<p:imageCropper\b` [g8]
- Calendar/DatePicker without typed binding → `LocalDate` (affects DataTable date filters). [g8]
- StreamedContent: constructors dep → `DefaultStreamedContent.builder()`; `ByteArrayContent`, `LazyDefaultStreamedContent` removed → `builder().stream(() -> ...)`. grep: `new DefaultStreamedContent\(`, `\b(ByteArrayContent|LazyDefaultStreamedContent)\b` [g8]
- DataTable `getFilters/setFilters` → `getFilterBy/setFilterBy`; `PrimeFaces#clearTableStates()` → `multiViewState()`. grep: `\.(getFilters|setFilters)\(`, `clear(Table|DataList)States\(` [g8]
- LazyDataModel `load` signature: sortBy is a Map, filter values are `FilterMeta`. Go straight to the 10.0+ form. grep: `\bload\s*\(\s*(final\s+)?int\s+\w+\s*,\s*(final\s+)?int\s+\w+\s*,\s*(final\s+)?String\b` [g8]
- `DynamicMenuModel` removed → `BaseMenuModel`/`DefaultMenuModel`; use builders; `addElement()` dep → `getElements().add()`. grep: `\bDynamicMenuModel\b`, `\.addElement\(` [g8]
- FileUpload: models `org.primefaces.model` → `org.primefaces.model.file`; `getContents()` → `getContent()`; `getInputstream()` → `getInputStream()`; `fileUploadListener` → `listener`; simple + `multiple` → `UploadedFiles`. grep: `org\.primefaces\.model\.(UploadedFile|DefaultUploadedFile)\b`, `\.getContents\(\)`, `\.getInputstream\(\)`, `fileUploadListener\s*=` [g8]
- DataExporter `repeat` removed (list ids instead); POI ≥ 4.1.1. grep: `<p:dataExporter\b[^>]*\brepeat=`, `<artifactId>poi` [g8]
- `[UI]` InputNumber (AutoNumeric): `emptyValue="sign"` → `always`; `symbolPosition` `prefix/suffix` → `p/s`; `decimalPlaces` default 2. grep: `emptyValue="sign"`, `symbolPosition="(prefix|suffix)"`, `<p:inputNumber\b` [g8]
- `[UI]` Timeline: new vis.js, `TimelineEvent` uses `LocalDateTime` + builder, many attrs dep. grep: `<p:timeline\b` [g8]
- `[UI]` Schedule: FullCalendar 4, `ScheduleEvent` uses `LocalDateTime` + `DefaultScheduleEvent.builder()`, `slotLabelFormat` removed, locale via `locale=`. grep: `<p:schedule\b`, `new DefaultScheduleEvent\(` [g8]

## 8.0 → 10.0

There is no 9.x.
- dep (with removal version): Calendar (17), Collector (11), DataGrid/DataList (17), FontAwesome (11), Grid CSS (kept in 17), jqPlot charts (13), Media (kept), NotificationBar (kept), Ribbon (11), Separator (16), Spacer (kept), ThemeSwitcher (11). Replace Calendar/DataGrid/DataList now even when targeting 16. [g10]
- `p:resolveWidgetVar` returns the bare name, not `PF('name')` → wrap in `PF('...')`. grep: `p:resolveWidgetVar\(` [g10]
- `[UI]` Animations jQuery → CSS; `showEffect`/`hideEffect` removed from many components. grep: `\b(showEffect|hideEffect)\s*=` [g10]
- `[UI]` `aristo` and `omega` removed; default `saga`. grep (web.xml): `<param-value>\s*(aristo|omega)\s*</param-value>` [g10]
- DataTable removed: `sortMeta`, `sortField`, `sortOrder`, `sortFunction`, `expandableRowGroups`, `nullSortOrder`, `caseSensitiveSort` on the table → `p:column field/sortOrder/sortFunction/...`, `p:headerRow expandable`. grep: `\b(sortMeta|sortField|expandableRowGroups)\s*=`, `\b(sortOrder|sortFunction|nullSortOrder|caseSensitiveSort)\s*=` (only a problem on the table/treeTable tag) [g10]
- `[UI]` DataTable/TreeTable `sortMode` default `multiple`, `allowUnsorting` false. [g10]
- Table `sortBy`/`filterBy` take `SortMeta`/`FilterMeta` (`SortMeta.builder()`), not Maps. Lazy auto-detected. [g10]
- LazyDataModel: implement only `load(int first, int pageSize, Map<String,SortMeta> sortBy, Map<String,FilterMeta> filterBy)`; read values via `FilterMeta#getFilterValue()`. grep: `\bload\s*\([^)]*List<SortMeta>`, `Map<String,\s*Object>\s+filters` [g10]
- `SortEvent`/`FilterEvent` no longer carry the sorted/filtered list → read from the bean. grep: `\b(SortEvent|FilterEvent)\b` [g10]
- TreeTable `filteredNode` → `filteredValue` (removed again in 17). grep: `filteredNode\s*=` [g10]
- Column `priority` → `responsivePriority`. grep: `\bpriority\s*=` [g10]
- `[UI]` Dock reimplemented in CSS; `itemWidth`, `maxWidth`, `proximity` dep. grep: `<p:dock\b` [g10]
- Diagram `paintStyle` keys `strokeStyle/fillStyle/lineWidth` → `stroke/fill/strokeWidth`. grep: `\b(strokeStyle|fillStyle|lineWidth)\s*:` [g10]
- Dashboard `disabled` (reorder) → `reordering`. grep: `<p:dashboard\b[^>]*\bdisabled=` [g10]
- FileUpload `performVirusScan` → `virusScan` (itself removed in 15); `VirusScanner#performVirusScan(InputStream)` → `scan(UploadedFile)`. grep: `performVirusScan` [g10]
- `[UI]` Bar chart `offset` no longer true by default. [g10]
- `p:layout`/`p:layoutUnit` removed → CSS (flex/grid), or PrimeFaces Extensions `pe:layout`. grep: `<p:layout(Unit)?\b` [g10]
- `p:editor` removed → `p:textEditor` (Quill; keep its sanitizer on, see 8.0). grep: `<p:editor\b` [g10]
- InputMask optional section `?` → `[ ]` (`999?-99` → `999[-99]`). grep: `<p:inputMask\b[^>]*\bmask="[^"]*\?` [g10]
- `[UI]` Schedule: FullCalendar 5, new DOM/classes; `eventRender` removed → `eventDidMount`; `ScheduleRenderingMode` → `ScheduleDisplayMode`; `isEditable` dep → `isResizable`/`isDraggable`. grep: `eventRender`, `ScheduleRenderingMode` [g10]
- CSV JS: `PrimeFaces.util.ValidationContext` → `PrimeFaces.validation.ValidationContext`, helpers → `PrimeFaces.validation.Utils`. grep: `PrimeFaces\.util\.ValidationContext` [g10]
- AutoComplete event `moreText` → `moreTextSelect`. grep: `event="moreText"` [g10]
- DataExporter: iText → OpenPDF; custom exporters write to `getOutputStream()` (API refactored again in 13). grep: `<artifactId>itext`, `extends\s+\w*Exporter\b` [g10]
- `[UI]` BreadCrumb renders WAI-ARIA markup; `p:slider` default range `min`. [g10]
- ThemeSwitcher replacement: `p:selectOneMenu` + `<p:ajax oncomplete="PrimeFaces.changeTheme(...)"/>`. [g10]

## 10 → 11

- Removed: `p:collector`, `p:ribbon`, `p:themeSwitcher`. grep: `<p:(collector|ribbon|themeSwitcher)\b` [g11]
- `[UI]` FontAwesome removed from the jar → self-host it or move to PrimeIcons (`pi pi-*`); drop `primefaces.FONT_AWESOME`. grep: `\bfa\s+fa-[a-z]`, `primefaces\.FONT_AWESOME` [g11]
- `[UI]` AutoComplete class `ui-autocomplete-emptyMessage` → `ui-autocomplete-empty-message`. grep: `ui-autocomplete-emptyMessage` [g11]
- `[UI]` Avatar `mix-blend-mode` → `ui-avatar-dark/light` classes. [g11]
- Barcode: `net.glxn:qrgen` → `io.nayuki:qrcodegen` (Okapi from 15). grep: `<artifactId>qrgen` [g11]
- `[UI]` Carousel and Galleria completely overhauled; most attributes removed/renamed → rewrite against the 11 docs. grep: `<p:(carousel|galleria)\b` [g11]
- Chart.js 2.9 → 3.5: custom `extender` JS needs Chart.js v3 migration; `setLineTension` → `setTension`, `getSteppedLine` → `getStepped`, `setAngelLines` → `setAngleLines`, `PolarAreaChartOptions#startAngle` → `RadialScales#startAngle`. grep: `\b(setLineTension|getSteppedLine|setAngelLines|getAngelLines)\b`, `\bextender\s*=` [g11]
- LazyDataModel must implement `int count(Map<String,FilterMeta>)`; drop `setRowCount` in `load`. grep: `extends\s+LazyDataModel\b`, `\.setRowCount\(` [g11]
- Non-lazy DataTable with selection, and any `p:rowExpansion`, require `rowKey`. grep: `<p:rowExpansion\b`, `<p:dataTable\b[^>]*\bselection=` [g11]
- `[UI]` Dialog `responsive="true"` by default; `DefaultMenuItem` `global="true"`; datascroller loader text not centred. grep: `<p:dialog\b` [g11]
- Media/PhotoCam: Flash removed. grep: `\.swf\b` [g11]
- `[UI]` PrimeFlex 3 (breaking class names; PF2 and PF3 can coexist; `primefaces-cli` migrates). [g11]
- Schedule is time-zone aware → set `clientTimeZone`. TreeNode is generic (`TreeNode<T>`). [g11]

## 11 → 12

- dep (rem 13): `p:lightBox` → Galleria, `p:ring`/`p:contentFlow` → Carousel, `p:repeat` → `ui:repeat`. [g12]
- `[UI]` PrimeFlex 3 is the standard; PF2 classes (`p-grid`, `p-col-*`, `p-md-*`, `p-mt-2`) → PF3 (`grid`, `col-*`, `md:col-*`, `mt-2`) via `primefaces-cli`. grep: `\bp-(grid|col|col-\d+|(sm|md|lg|xl)-\d+)\b` [g12]
- DataTable row select mode `checkbox` → `none`. grep: `rowSelectMode="checkbox"` [g12]
- Filter match mode `range` removed → `between`. grep: `filterMatchMode="range"`, `MatchMode\.RANGE` [g12]
- `[UI]` Captcha `theme` default `auto`. grep: `<p:captcha\b` [g12]
- Chart models: `beginAtZero` → `CartesianLinearAxes`; `CartesianScaleLabel.labelString` → `CartesianScaleTitle` `title.text`; `ticks.suggestedMax/Min` → axes; `gridLines` → `grid`; `lineTension` → `tension`; `steppedLine` → `stepped`. grep: `\b(CartesianScaleLabel|setLabelString|GridLines|setGridLines|setOffsetGridLines|setTickMarkLength)\b` [g12]
- GMap marker `icon` is `Object`; models/events generic. [g12]
- Printer `title` removed → `configuration="title: '...'"`. grep: `<p:printer\b[^>]*\btitle=` [g12]
- Schedule events moved to `org.primefaces.event.schedule`. grep: `import org\.primefaces\.event\.Schedule` [g12]
- `[UI]` TextEditor theme-aware (legacy/no theme: add CSS vars). `[UI]` Tree state classes moved label → content. grep: `\.ui-treenode-label\.ui-state-` [g12]

## 12 → 13

- Removed: jqPlot `p:chart` (incl. `MeterGauge`) and `org.primefaces.model.chart.*` → on a 13.x target, the per-type Chart.js tags (`p:lineChart`, `p:barChart`, … with `org.primefaces.model.charts.*`). `<p:chart>` with raw JSON or XDEV `chartjs-java-model` arrives in 14.0, so use it only when the target is 14+; 15.0 removes the per-type tags. grep: `<p:chart\b[^>]*\btype=`, `org\.primefaces\.model\.chart\.` [g13]
- Removed: `p:lightBox`, `p:ring`, `p:contentFlow`, `p:repeat`. grep: `<p:(lightBox|ring|contentFlow|repeat)\b` [g13]
- `UIColumn#filterOptions` removed → `filter` facet. grep: `filterOptions\s*=` [g13]
- `[UI]` IE support removed entirely. Open Sans font removed from jar. grep: `Open Sans|open-sans` [g13]
- dep: tabular layouts of DataGrid, PanelGrid, SelectManyCheckbox, SelectOneRadio; `p:watermark` (rem 14); `DashboardColumn` (rebuilt again in 17); `WidgetBuilder.init(String,String,String)`; JSF 2.0/2.1 (rem 14). [g13]
- `[UI]` Chips `separator` default null. ColorPicker → Coloris, value includes `#`. grep: `<p:colorPicker\b` [g13]
- Dashboard models → `org.primefaces.model.dashboard`; `addColumn` → widgets. grep: `import org\.primefaces\.model\.(DashboardModel|DefaultDashboardModel|DashboardColumn|DefaultDashboardColumn)\b` [g13]
- DataExporter API refactored; register custom exporters with `DataExporters.register(DataTable.class, X.class, "pdf")`. [g13]
- `[UI]` `p:menu` honours `p:submenu expanded` (default false) → set `expanded="true"`. grep: `<p:submenu\b` [g13]
- `[UI]` PanelGrid default `layout="grid"`, `columns` must divide 12; legacy: `layout="tabular" columns="0"`. grep: `<p:panelGrid\b` [g13]
- SelectCheckboxMenu `scrollHeight` is a String; SelectOneMenu `autoWidth` is a String (default `auto`). grep: `autoWidth\s*=` [g13]
- `[UI]` `p:confirm` default icon removed. grep: `<p:confirm\b` [g13]
- TextEditor `height` is a String (`200px`). grep: `<p:textEditor\b[^>]*\bheight="\d+"` [g13]
- `[UI]` ChartOptions `responsive`/`maintainAspectRatio` on by default. grep: `\w+ChartOptions\b` [g13]

## 13 → 14

- Java 11 minimum; JSF 2.0–2.2 removed (JSF 2.3 required). This is phase-2 territory. grep (pom/gradle): `<maven\.compiler\.(source|target|release)>\s*1\.[5-8]`, `sourceCompatibility\s*=\s*['"]?1\.[5-8]` [g14]
- Search expressions delegate to Faces 2.3+; ones that worked in 13 may fail → make them valid Faces 2.3 expressions (issue 10435). [g14]
- `[UI]` `prefers-reduced-motion: reduce` disables PF animations. [g14]
- Removed: `p:watermark` → `pt:placeholder`; `HazelcastCacheProvider`; `ImmutableSavedState`; `SearchExpressionFacade` → `SearchExpressionUtils`. grep: `<p:watermark\b`, `\b(HazelcastCacheProvider|ImmutableSavedState|SearchExpressionFacade)\b` [g14]
- dep (rem 15): Commons FileUpload, `p:inputSwitch`, per-type `<p:xxxChart>`, FileUpload `sizeLimit/fileLimit/allowTypes/invalid*Message`. [g14]
- `[UI]` `primefaces.CLIENT_SIDE_LOCALISATION` default true. [g14]
- AutoComplete `dropdownAriaLabel`, `emptyMessage`, `resultsMessage` → client locale keys (`emptyMessage` reinstated in 15). grep: `\b(dropdownAriaLabel|resultsMessage)\s*=` [g14]
- `<p:chart>` accepts raw JSON or XDEV model; `p:barChart` uses `List<Object>`. [g14]
- ColumnToggler `toggle` event is `ColumnToggleEvent`. Locale `firstDay` → `firstDayOfWeek`. grep: `\bfirstDay\s*:` [g14]
- DataTable custom `sortFunction(Object, Object)` needs 3rd param `SortMeta`. grep: `sortFunction\s*=` [g14]
- `JpaLazyDataModel` → `JPALazyDataModel.builder()` (no constructors). grep: `\bJpaLazyDataModel\b` [g14]
- `LazyDataModel#getRowData(rowIndex, sortBy, filterBy)` → `loadOne()`. grep: `\bgetRowData\s*\(\s*(final\s+)?int\b` [g14]
- `[UI]` DataTable `cellNavigation` default true. [g14]
- Selection renames: `rowSelectMode` → `selectionRowMode`, `disabledSelection` → `selectionDisabled`, `disabledTextSelection` → `selectionTextDisabled`, `p:column selectionMode` → `selectionBox="true"` (table `selectionMode` inferred from `selection` binding). grep: `\b(rowSelectMode|disabledSelection|disabledTextSelection)\s*=`, `<p:column\b[^>]*\bselectionMode\s*=` [g14]
- FileUpload: custom `UploadedFile` impls need `getWebkitRelativePath()`; client validation needs CSV enabled; `[UI]` simple `auto=true` hides filename (`displayFilename="true"`); `dropZone` needs explicit `mode="advanced"` (+ `auto="true"`); add explicit `<p:message>` for validation errors. grep: `implements\s+UploadedFile\b`, `dropZone\s*=` [g14]
- Menubar `delay` → `showDelay` (+ `hideDelay`). grep: `<p:menubar\b[^>]*\bdelay\s*=` [g14]
- Paginator and PickList labels moved to client `locale-xx.js`; PickList POJOs need `equals/hashCode`. grep: `\b(addLabel|addAllLabel|removeLabel|removeAllLabel|moveUpLabel|moveTopLabel|moveDownLabel|moveBottomLabel)\s*=` [g14]
- SelectOneRadio `plain` removed. SelectCheckboxMenu `f:selectItem` needs `itemLabel`. grep: `<p:selectOneRadio\b[^>]*\bplain=` [g14]
- TreeTable `cloneOnFilter` removed. grep: `cloneOnFilter\s*=` [g14]
- `[UI]` Tooltip `showDelay` 150 → 400 ms. grep: `<p:tooltip\b` [g14]

## 14 → 15

15.x is the last javax line and ships a `jakarta` classifier (phase 2 end / phase 3 platform).
- `[UI]` Legacy ThemeRoller themes "will not render correctly" → supported theme + app CSS. grep (web.xml/pom): ThemeRoller names in `primefaces.THEME`, `org.primefaces.themes` / `all-themes` artifacts [g15]
- `[UI]` Themes other than saga moved to `org.primefaces:primefaces-themes` (same version); `saga/arya/vela` → `saga-blue/arya-blue/vela-blue` (old names rem 16). [g15]
- `[UI]` Paginator renders `button`, not `a` → retarget CSS/JS. grep: `ui-paginator[^{]*\ba\b|a\.ui-paginator` [g15]
- Removed: per-type Chart.js tags and `org.primefaces.model.charts.*` → `<p:chart value="json">` or XDEV `software.xdev:chartjs-java-model`. grep: `<p:(bar|line|pie|donut|polarArea|radar|bubble|scatter|ohlc|meterGauge)Chart\b`, `org\.primefaces\.model\.charts\.` [g15]
- Removed: `p:inputSwitch` → `p:toggleSwitch`. grep: `<p:inputSwitch\b` [g15]
- Removed: Commons FileUpload → native Servlet multipart only. Delete `commons-fileupload` dep, `FileUploadFilter` filter + mapping, `primefaces.UPLOADER`; ensure `<multipart-config>` on FacesServlet (inferred). grep: `commons-fileupload`, `FileUploadFilter`, `primefaces\.UPLOADER` [g15]
- Removed: `primefaces.LEGACY_WIDGET_NAMESPACE` → all widget access via `PF()`. grep: `LEGACY_WIDGET_NAMESPACE` [g15]
- Removed: deprecated `layout="grid"` of DataGrid, SelectOneRadio, SelectManyCheckbox → `layout="responsive"` (guide wording is ambiguous; check the 15 docs per component). grep: `<p:(selectOneRadio|selectManyCheckbox|dataGrid)\b[^>]*\blayout\s*=\s*"grid"` [g15]
- Removed JS: `PrimeFaces.setCaretToEnd`, `getSelection`, `hasSelection`. grep: `PrimeFaces\.(setCaretToEnd|getSelection|hasSelection)\(` [g15]
- Removed: `autocomplete="off"` on hidden inputs. [g15]
- dep: `p:separator` (rem 16), `p:spacer` (kept), `importEnum allSuffix` → key `ALL_VALUES`. grep: `<p:spacer\b`, `allSuffix\s*=` [g15]
- `[UI]` AutoComplete `emptyMessage` reinstated, default "No records found.". [g15]
- `[UI]` Barcode → Okapi (replace `barcode4j`/`qrcodegen` deps); new `magnification` default 2.0. grep: `<artifactId>(barcode4j|qrcodegen)`, `<p:barcode\b` [g15]
- `org.primefaces.component.api.UIData` → `PrimeUIData`. grep: `org\.primefaces\.component\.api\.UIData\b` [g15]
- `primefaces.HTML5_COMPLIANCE` default `auto` (removed in 16). [g15]
- Calendar `defaultMillisec` → `defaultMillisecond`. DatePicker `yearNavigator` is a String (`'true'|'input'|'select'|'false'`). grep: `defaultMillisec\s*=` [g15]
- FeedReader: ROME → rssreader. grep: `<artifactId>rome` [g15]
- FileUpload removed: `sizeLimit`, `fileLimit`, `allowTypes`, `virusScan`, `invalidSizeMessage`, `invalidFileMessage`, `fileLimitMessage` → `<p:validateFile sizeLimit=.. fileLimit=.. allowTypes=../>` + PF i18n keys (`primefaces.FileValidator.*`); `dragDropSupport` → `dragDrop`; `p:validateFile validateContentType` → `contentType`. grep: `\b(sizeLimit|fileLimit|allowTypes|virusScan|invalidSizeMessage|invalidFileMessage|fileLimitMessage)\s*=`, `dragDropSupport\s*=`, `validateContentType\s*=` [g15]
- InputNumber `padControl` is a String. [g15]
- `[UI]` Empty menu containers (Breadcrumb, ContextMenu, MegaMenu, Menu, Menubar, MenuButton, PanelMenu, SlideMenu, Stack, Steps, TabMenu, TieredMenu) and toolbars (also separator-only) no longer rendered. [g15]
- `[UI]` ProgressBar label rendered inside the value div. grep: `<p:progressBar\b` [g15]
- TreeNode `getChildren()` returns `TreeNodeChildren`; `CheckboxTreeNode extends DefaultTreeNode`; `TreeNodeList` dep. [g15]
- TriStateCheckbox value must be `Boolean` (`null/true/false`). grep: `<p:triStateCheckbox\b` [g15]

## 15 → 16

PrimeFaces 16 is jakarta-only (Jakarta Faces 4.0+). Do phase 3 (namespace switch on PF 15 `jakarta` classifier) first, then this hop.

PrimeFaces items:
- Drop `<classifier>jakarta</classifier>`: it does not exist for 16+, resolution fails. grep: `<classifier>jakarta</classifier>` [g16]
- Custom widgets using `PrimeFaces.widget.X = PrimeFaces.widget.Y.extend({ init: function(cfg){ this._super(cfg) } })` → `class X extends PrimeFaces.widget.Y { init(cfg){ super.init(cfg) } }; PrimeFaces.widget.X = X;`. Prototype overrides mostly still work; call super via `Object.getPrototypeOf(PrimeFaces.widget.Y).prototype.m.call(this, ...)`. TS types → `PrimeType` namespace. grep: `PrimeFaces\.widget\.\w+\.extend\(`, `this\._super\(` [g16]
- Bundled jQuery is 4.0.0 (jQuery UI 1.14.1). jQuery 4 removed `$.trim`, `$.isArray`, `$.parseJSON`, `$.isFunction`, `$.isNumeric`, `$.isWindow`, `$.type`, `$.now`, `$.camelCase`, `$.nodeName` (upstream jQuery release notes, not in the PF guide) → native equivalents. grep: `\$\.(trim|isArray|parseJSON|isFunction|isNumeric|isWindow|type|now|camelCase|nodeName)\(` [lib16]
- `primefaces.HTML5_COMPLIANCE` and `Html5FacesContextFactory` removed. grep: `HTML5_COMPLIANCE|Html5FacesContextFactory` [g16]
- `PrimeClientWindowLifecycleFactory` removed → `<factory><client-window-factory>org.primefaces.clientwindow.PrimeClientWindowFactory</client-window-factory></factory>` in faces-config. grep: `PrimeClientWindowLifecycleFactory` [g16]
- `[UI]` PrimeFlex 4.0.0: colour vars `--red-500` → `--p-red-500`. grep: `var\(--(blue|green|yellow|cyan|pink|indigo|teal|orange|bluegray|purple|red|gray|surface)-\d{2,3}\)` [g16]
- `MixedClientBehaviorHolder#getUnobstrusiveEventNames()` → `getUnobtrusiveClientBehaviorEventKeys()` returning `Collection<PrimeClientBehaviorEventKeys>`; `UNOBSTRUSIVE_EVENT_KEYS` → `UNOBTRUSIVE_EVENT_KEYS`. grep: `Unobstrusive|UNOBSTRUSIVE` [g16]
- `[UI]` GraphicImage `cache` default false. grep: `<p:graphicImage\b` [g16]
- `TreeNodeList` removed → `List<TreeNode>`. grep: `\bTreeNodeList\b` [g16]
- `[UI]` `p:separator` removed → `p:divider`. grep: `<p:separator\b` [g16]
- `[UI]` DataTable class `ui-filter-togglable` → `ui-filter-toggleable`. grep: `ui-filter-togglable` [g16]
- `[UI]` `paginatorPosition` default `both` → `bottom` (DataTable, DataView, DataGrid, DataList, TreeTable) → add `paginatorPosition="both"` where no explicit value. grep: `\bpaginator\s*=\s*"(true|#\{)` [g16]
- Selenium `SelectCheckboxMenu#togglPanel()` → `togglePanel()`. grep: `togglPanel\(` [g16]
- `[UI]` Dialog markup gains `ui-dialog-box` wrapper; `ui-dialog` is now the full-viewport scroll layer; `style`/`styleClass` sizing → `boxStyle`/`boxStyleClass` (16.0.2+) or `width`/`height`; `blockScroll="true"` without `modal="true"` (or with `positionType="absolute"`) throws `IllegalArgumentException`; body gets `ui-dialog-open`. grep: `<p:dialog\b[^>]*\b(style|styleClass)\s*=`, `blockScroll\s*=`, `\.ui-dialog\b` (CSS) [g16]
- AccordionPanel `activeIndex` → `active` (alias dep; TabView follows in 17). grep: `\bactiveIndex\s*=` [g16]
- `[UI]` SelectOneButton reworked to native radios: `span.ui-button-text` → `label.ui-button-text`; focus styling via `.ui-state-focus`. grep: `span\.ui-button-text` [g16]

Platform (Faces 4 / jakarta) items that block PF 16. Fix them in phase 2 (CDI on javax) and phase 3 (namespace switch, OpenRewrite `JakartaEE10`/`JakartaEE11`); sources: [rpt], [mel], [bal].
- `javax.faces.bean` (`@ManagedBean`, its scopes, `@ManagedProperty`) removed in Faces 4 → CDI `@Named` + `jakarta.enterprise.context.*` / `jakarta.faces.view.ViewScoped`, `@ManagedProperty` → `jakarta.faces.annotation.ManagedProperty`. Never pair `@Named` with `javax.faces.bean.ViewScoped` (wrong lifecycle). Passivating scopes need `Serializable`. grep: `javax\.faces\.bean\.`, `@ManagedBean\b`, `@ManagedProperty\b` [rpt]
- `faces-config.xml` `<managed-bean>` entries and `eager=true` beans: convert by hand. grep: `<managed-bean>`, `eager\s*=\s*true` [rpt]
- `javax.faces.el` (MethodBinding/ValueBinding), JSP views, `ResourceResolver` removed in Faces 4. grep: `javax\.faces\.el\.`, `\b(MethodBinding|ValueBinding)\b` [bal]
- All `javax.*` EE packages → `jakarta.*` (faces, servlet, el, inject, enterprise, annotation, validation, persistence, ejb, ws.rs, xml.bind). grep: `import javax\.(faces|servlet|el|inject|enterprise|annotation|validation|persistence|ejb|ws\.rs|xml\.bind|transaction|json|mail)\.` [rpt]
- Descriptors: `javax.faces.*` context params → `jakarta.faces.*` (e.g. `PROJECT_STAGE`); JNDI `jsf/ClientSideSecretKey`, `jsf/FlashSecretKey`, `jsf/ProjectStage` → `faces/...` (OpenRewrite skips ProjectStage; a missed key silently falls back to a random key). grep: `javax\.faces\.[A-Z_]+`, `\bjsf/(ClientSideSecretKey|FlashSecretKey|ProjectStage)\b` [bal], [rpt]
- JS: `jsf.ajax`/`jsf.util`/`window.jsf` → `faces.*`; hidden field `javax.faces.ViewState` → `jakarta.faces.ViewState` (custom JS, tests). grep: `\bjsf\.(ajax|util|getViewState|getClientWindow)\b`, `javax\.faces\.ViewState` [bal]
- Composite components: `id="#{cc.clientId}"` throws in Faces 4. grep: `id="#\{cc\.clientId\}"` [mel]
- Commons FileUpload is unsupported on jakarta; ensure the 15.0 removal is done. [dis43]
- XHTML namespaces: move `http://java.sun.com/jsf/*` / `http://xmlns.jcp.org/jsf/*` to `jakarta.faces.*` URNs and `http://primefaces.org/ui` to `primefaces` (not required for 16; Faces 5 drops the old URIs). [bal]
- Java 11 removed JAXB/JAX-WS/`javax.annotation` from the JDK (relevant from PF 14 / Java 11). grep: `sun\.misc\.BASE64` [rpt]

## 16 → 17 PROVISIONAL – milestone only

17.0.0-M1 only. Do not target it; on the 16 step, avoid new code that the items below would break. Requires Java 17+, Faces 4.0/4.1, Chrome/Edge 123+, Firefox 128+, Safari 18+.

Themes and CSS:
- `[UI]` SASS themes (saga, arya, vela, nova, luna, bootstrap4, material, old aura...) and the `primefaces-themes` jar removed → token themes `aura` (default), `lara`, `nora`, `material`, `metal`, `glass`. Remove the dependency; set `primefaces.THEME` to a new name (old names point to a missing stylesheet; Development stage logs a warning). Custom theme-designer SASS themes stop working. grep: `<artifactId>primefaces-themes</artifactId>`, SASS theme names in `primefaces.THEME` [g17]
- `[UI]` Default `color-scheme: light dark` → set `:root{color-scheme:light}` for light-only apps. Dark mode is `color-scheme`, not a theme. [g17]
- `[UI]` SASS CSS variables gone (`--primary-color`, `--surface-*`, `--text-color`, `--font-family`, `--border-radius`, `--focus-ring`, `--maskbg`, `--blue-500`...) → `--p-*` tokens. grep: `var\(--(primary-color|surface-|text-color|font-family|border-radius|focus-ring|maskbg)` [g17]
- `[UI]` Token themes (aura, lara, nora, metal) set no font → set `body{font-family:...}`. [g17]
- `[UI]` All `ui-*` classes → `p-*` (`ui-widget` → `p-component`, `ui-widget-content` → `p-component-content`, `ui-widget-header` → `p-component-header`, `ui-state-*` → `p-state-*`, `ui-fluid` → `p-fluid`, `ui-inputfield` → `p-inputfield`, `ui-c` → `p-c`, `ui-helper-hidden(-accessible)` → `p-hidden(-accessible)`). Grid CSS (`ui-g`, `ui-g-*`, `ui-sm/md/lg/xl-*`, `ui-grid*`) and the `p:keyboard` popup keep `ui-`. Applies to app CSS, JS selectors, `styleClass`, and Selenium/Playwright locators. grep: `\.ui-(?!g\b|g-|sm-|md-|lg-|xl-|grid)[a-z]` (CSS), `ui-` in `styleClass`/JS strings/`By.className` [g17]
- `[UI]` Hook classes that silently do nothing under the old name: `p-confirmdialog-yes/-no`, `p-confirm-popup-yes/-no`, `p-notificationbar-close`, `p-float-label`. grep: `\bui-(confirmdialog-(yes|no)|confirm-popup-(yes|no)|notificationbar-close|float-label)\b` [g17]
- `[UI]` `ui-shadow`, `ui-corner-*`, `ui-helper-clearfix`, `ui-helper-reset` no longer rendered or available → own CSS / tokens (`--p-dialog-shadow`, `var(--p-content-border-radius)`). grep: `\bui-(shadow|corner-\w+|helper-(clearfix|reset|hidden|hidden-accessible))\b` [g17]
- `[UI]` jQuery UI icon classes (`ui-icon-*`) replaced by `p-icon` semantic classes; `icon="ui-icon-check"` is no longer styled → PrimeIcons. grep: `\bicon\s*=\s*"[^"]*\bui-icon` [g17]
- `[UI]` Icon attributes removed (configured in CSS vars instead): panel `closeIcon/collapsedIcon/expandedIcon/menuIcon`, breadCrumb `homeIcon`, chip `removeIcon`, dataView `gridIcon/listIcon`, datePicker `triggerButtonIcon`, fileUpload `chooseIcon/uploadIcon/cancelIcon`, galleria `closeIcon`, rowToggler `expandIcon/collapseIcon`, scrollTop `icon`, spinner `upIcon/downIcon`, triStateCheckbox `stateOne/Two/ThreeIcon`. grep: `\b(closeIcon|collapsedIcon|expandedIcon|menuIcon|homeIcon|removeIcon|gridIcon|listIcon|triggerButtonIcon|chooseIcon|uploadIcon|cancelIcon|expandIcon|collapseIcon|upIcon|downIcon|stateOneIcon|stateTwoIcon|stateThreeIcon)\s*=` [g17]
- `[UI]` Loading bar + row fade on DataTable/TreeTable/DataView after 250 ms (CSS off-switch in the restore table). Menubar/MegaMenu/TieredMenu facets render as `div` outside the list. Effects use Web Animations; `fade` without `mode` toggles. [g17]

Components:
- `[UI]` `p:calendar` removed → `p:datePicker`; `$.datepicker`, `$.fn.datetimepicker`, `$.fn.timepicker` gone; message keys `primefaces.calendar.*` → `primefaces.datepicker.*`; `BaseCalendarRenderer` → `BaseDatePickerRenderer`; Selenium `Calendar` removed. grep: `<p:calendar\b`, `\$\.datepicker|\.(datetimepicker|timepicker)\(`, `primefaces\.calendar\.`, `BaseCalendarRenderer` [g17]
- `[UI]` `p:dataGrid`/`p:dataList` removed → `p:dataView` (`layout="grid"` + `<p:dataViewGridItem columns="3">`; `<p:dataViewListItem>`); `rowStyle(Class)` → `gridRowStyle(Class)`; `dataList type="ordered|definition"` and `tap/taphold` have no replacement (`ui:repeat`). grep: `<p:data(Grid|List)\b` [g17]
- `p:outputPanel deferred="true"` dep → `<p:deferred mode=...>`. grep: `\bdeferred\s*=\s*"true"` [g17]
- `pe:triStateManyCheckbox` → `p:triStateManyCheckbox` (only `change` event); `pe:javascript` → `p:callback`. grep: `<pe:(triStateManyCheckbox|javascript)\b` [g17]
- AjaxExceptionHandler `onexception` args `errorName/errorMessage` → `type/message`. grep: `onexception\s*=\s*"[^"]*\b(errorName|errorMessage)\b` [g17]
- `executeScript` and EL `oncomplete` run before `oncomplete` again (16 ran them after). [g17]
- Submitted disabled select items now fail validation. `f:selectItems` over a `Map`: `var` is the `Map.Entry` → `#{item.value}`/`#{item.key}`. [g17]
- Dashboard model rebuilt again: `DashboardWidget`/`DefaultDashboardWidget` removed → `DefaultDashboardColumn` + `DefaultDashboardItem`. grep: `\b(Default)?DashboardWidget\b` [g17]
- TreeTable `filteredValue` and `cloneOnFilter` removed (use `getFilteredNodes()`/`getVisibleChildren()`). SubTable group header/footer text escaped. Tree checkbox selection respects `selectable=false`. [g17]
- FileUpload callbacks get p:ajax-style args (simple `oncomplete(args)` used to get the XHR); uploads honour `primefaces.RESET_VALUES`. MegaMenu `activeIndex` semantics changed. TabView `activeIndex` → `active` (dep). [g17]

JavaScript:
- jQuery UI, Touch Punch and `jquery/jquery-plugins.js` removed: `$.ui`, `$.widget`, `$.effects`, `$.position`, `$(el).draggable/droppable/sortable/resizable/slider/effect`, `.position({my,at,of})`, `$.fn.uniqueId`, `$.fn.scrollParent` → `PrimeFaces.interactions.*`, `PrimeFaces.utils.position`, `PrimeFaces.effects.*`, component APIs. grep: `\.(draggable|droppable|sortable|resizable|slider|effect|selectable)\(`, `\$\.(ui|widget|effects|position)\b`, `jquery-plugins\.js` [g17]
- Plugins removed: `$.browser`, caret position, rangyinputs (`$.fn.getSelection`...), mousewheel, `$.fn.disableSelection/enableSelection`, TouchSwipe (`$.fn.swipe`), KeyFilter (`$.fn.keyfilter`), Knob/Signature/jScrollPane plugins. grep: `\$\.browser\b|\.(getCaretPosition|getCursorPosition|disableSelection|enableSelection|swipe|keyfilter|knob|signature|jScrollPane)\(` [g17]
- `widgetVar` dep → `ref` (`PF('x')` unchanged); `@widgetVar(x)` → `@ref(x)`; `p:resolveWidgetVar`/`p:closestWidgetVar` → `p:resolveRef`/`p:closestRef`; `cfg.widgetVar` → `cfg.ref`. grep: `\bwidgetVar\s*=`, `@widgetVar\(`, `p:(resolveWidgetVar|closestWidgetVar)\(`, `\.widgetVar\b` (JS) [g17]
- Generated names `widget_<clientId>` → `pf_<clientId>`; set an explicit `ref`. grep: `PF\(\s*['"]widget_` [g17]
- `PrimeFaces.widget.*` → `PrimeFaces.component.*`, `PrimeFaces.widgets` → `PrimeFaces.components`, `BaseWidget/DeferredWidget` → `BaseComponent/DeferredComponent`, `getWidgetById` → `getComponentById` (aliases dep). Lifecycle callbacks `widgetPostConstruct` etc. → `clientPostConstruct` and now also run on ajax update (`refresh` param). grep: `PrimeFaces\.widgets\b`, `PrimeFaces\.(getWidgetById|getWidgetsByType)\(`, `widget(Pre|Post)(Construct|Refresh|Destroy)` [g17]

Java API (custom components/renderers/tests):
- `org.primefaces.component.api.Widget` → `PrimeClientComponent` (`resolveWidgetVar()` → `resolveRef()`); `WidgetBuilder` → `ComponentScriptBuilder`; `PrimeFaces.current().resolveWidget` → `resolveClientComponent`; `HTML.WIDGET_VAR` → `HTML.REF` (`data-p-ref`); Selenium `getWidget*` → `getClient*`. grep: `\bWidgetBuilder\b`, `HTML\.WIDGET_VAR`, `\.resolveWidget\(`, `import org\.primefaces\.component\.api\.Widget;` [g17]

## Guide links

[g3.3]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/3_3.md
[g3.4]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/3_4.md
[g3.5]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/3_5.md
[g4]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/4_0.md
[g5]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/5_0.md
[g6]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/6_0.md
[g6.1]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/6_1.md
[g6.2]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/6_2.md
[g7]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/7_0.md
[g8]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/8_0.md
[g10]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/10_0_0.md
[g11]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/11_0_0.md
[g12]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/12_0_0.md
[g13]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/13_0_0.md
[g14]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/14_0_0.md
[g15]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/15_0_0.md
[g16]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/16_0_0.md
[g17]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/17_0_0.md
[g17t]: https://github.com/primefaces/primefaces/blob/master/docs/migrationguide/templates_17_0_0.md
[lib16]: https://github.com/primefaces/primefaces/blob/master/docs/16_0_0/core/thirdpartylibs.md
[rpt]: https://docs.openrewrite.org/recipes/java/migrate/jakarta/facesmanagedbeansremoved
[bal]: https://balusc.omnifaces.org/2021/11/whats-new-in-faces-40.html
[mel]: https://melloware.com/blog/jakarta-ee-upgrade/
[dis43]: https://github.com/orgs/primefaces/discussions/43
