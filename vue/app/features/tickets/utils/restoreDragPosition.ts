/**
 * vue-draggable-plus（SortableJS）はドラッグ中に DOM を直接動かす。
 * 保存結果は store から Vue が描き直すので、先に DOM を元の位置（oldIndex）へ戻しておく。
 * 戻さないと、保存を飛ばした・失敗したときにカードが別の列に残る。
 */
export function restoreDragPosition(
  item: HTMLElement,
  from: HTMLElement,
  oldIndex: number,
): void {
  item.remove();
  from.insertBefore(item, from.children[oldIndex] ?? null);
}
