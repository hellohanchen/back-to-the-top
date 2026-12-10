export function fastbreakSeries(days) {
  return {
    name: 'Fast break line ups (classic)',
    type: 'line',
    connectNulls: true,
    data: days.map(({fastbreak}) => fastbreak?.status === 'no-contest' ? null : fastbreak?.lineups ?? null),
  };
}
