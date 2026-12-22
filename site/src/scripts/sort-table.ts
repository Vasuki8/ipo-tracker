/** Sorting for tables whose headers hold <button command="--sort">. */
const collator = new Intl.Collator('en-IN', { numeric: true, sensitivity: 'base' });
export type Direction = 'ascending' | 'descending';

/** Blanks go last whichever way the column is sorted. */
export function compare(a: string | number | undefined, b: string | number | undefined, direction: Direction): number {
  const blank = (x: unknown) => x === undefined || x === '';
  if (blank(a) || blank(b)) return Number(blank(a)) - Number(blank(b));
  const order = typeof a === 'number' && typeof b === 'number' ? a - b : collator.compare(String(a), String(b));
  return direction === 'ascending' ? order : -order;
}

export function onSort(table: HTMLTableElement, sort: (th: HTMLTableCellElement, direction: Direction) => void): void {
  const press = (button: HTMLElement) => {
    const th = button.closest('th')!;
    // Numbers are more useful from the top first.
    const first: Direction = th.dataset.type === 'number' ? 'descending' : 'ascending';
    const now = th.getAttribute('aria-sort');
    const direction = now ? (now === 'ascending' ? 'descending' : 'ascending') : first;
    for (const cell of table.tHead!.rows[0]!.cells) cell.removeAttribute('aria-sort');
    th.setAttribute('aria-sort', direction);
    sort(th, direction);
  };
  if ('commandForElement' in HTMLButtonElement.prototype) {
    table.addEventListener('command', (ev) => {
      const e = ev as Event & { command: string; source: HTMLElement };
      if (e.command === '--sort') press(e.source);
    });
  } else {
    for (const b of table.tHead!.querySelectorAll('button')) b.addEventListener('click', () => press(b));
  }
}

/** For tables that are already on the page in full: move the rows that are there. */
export function sortInPlace(table: HTMLTableElement, status: Element): void {
  onSort(table, (th, direction) => {
    const body = table.tBodies[0]!;
    const rows = [...body.rows].map((row) => {
      const cell = row.cells[th.cellIndex]!;
      const raw = cell.dataset.value ?? cell.textContent!.trim();
      return { row, key: th.dataset.type === 'number' ? (raw === '' ? undefined : Number(raw)) : raw };
    });
    rows.sort((a, b) => compare(a.key, b.key, direction));
    body.append(...rows.map((r) => r.row));
    status.textContent = `Sorted by ${th.textContent!.trim()}, ${direction}`;
  });
}
