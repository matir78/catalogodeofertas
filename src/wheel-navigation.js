export function bindWheelNavigation(stage, turn, canTurn) {
  let accumulatedDelta = 0;
  let lastTurnAt = 0;
  let resetTimer;

  stage.addEventListener('wheel', (event) => {
    if (event.defaultPrevented || !canTurn()) return;

    event.preventDefault();
    const rawDelta = Math.abs(event.deltaY) >= Math.abs(event.deltaX)
      ? event.deltaY
      : event.deltaX;
    const delta = event.deltaMode === WheelEvent.DOM_DELTA_LINE
      ? rawDelta * 16
      : event.deltaMode === WheelEvent.DOM_DELTA_PAGE
        ? rawDelta * stage.clientHeight
        : rawDelta;

    accumulatedDelta += delta;
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => { accumulatedDelta = 0; }, 180);

    if (Math.abs(accumulatedDelta) < 45 || performance.now() - lastTurnAt < 420) return;

    const direction = Math.sign(accumulatedDelta);
    accumulatedDelta = 0;
    lastTurnAt = performance.now();
    turn(direction);
  }, {passive: false});
}
