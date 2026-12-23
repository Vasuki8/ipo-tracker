/** The page was built on some earlier day. Put each IPO under the right heading for today's date in India. */
import { status, today, when } from '../lib/offers';

export function regroup(root: ParentNode, on = today()): void {
  for (const el of root.querySelectorAll<HTMLElement>('[data-offer]')) {
    const o = { opens: el.dataset.opens!, closes: el.dataset.closes! };
    const label = el.querySelector('[data-when]');
    if (label) label.textContent = when(o, on);
    const box = el.closest('[data-offers]');
    const now = el.closest<HTMLElement>('[data-group]');
    if (!box || !now || now.dataset.group === status(o, on)) continue;
    // A list that leaves out closed IPOs has nowhere to put them
    const to = box.querySelector(`[data-group="${status(o, on)}"]`);
    if (to) to.append(el);
    else el.remove();
  }
  for (const group of root.querySelectorAll('[data-group]'))
    group.parentElement!.querySelector<HTMLElement>('[data-none]')!.hidden = group.children.length > 0;
}
