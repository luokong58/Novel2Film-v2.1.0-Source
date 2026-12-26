const paths = {
  restore: 'M3 11a9 9 0 1 1 2.2 7M3 5v6h6M12 7v5l3 2',
  upload: 'M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5',
  book: 'M12 6c-3-2-6-2-10-1v14q6-1.5 10 1 4-2.5 10-1V5q-6-1.5-10 1v14',
  next: 'm9 5 7 7-7 7',
  plus: 'M12 5v14M5 12h14',
  close: 'M6 6l12 12M6 18 18 6',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  back: 'M20 12H4m7-7-7 7 7 7',
  search: 'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0ZM16 16l5 5',
  sort: 'M3 6h11M3 12h8M3 18h5M18 5v14m-3-3 3 3 3-3',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v4m10-4v4M3 10h18',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 7v5l3 2',
  down: 'm6 9 6 6 6-6',
  external: 'M6 18 18 6M6 6h12v12',
  alert: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 7v6m0 3v.2',
  computer: 'M5 4h14q1 0 1 1v11H4V5q0-1 1-1ZM2 20h20',
  page: 'M6 2h8l5 5v14H5V2ZM14 2v6h5M9 12h6m-6 4h4',
  film: 'M3 10h18v9q0 2-2 2H5q-2 0-2-2ZM3 10 2 6l18-4 1 4ZM7 5l3 3M14 3.5l3 3M9 10l-3 4h13m-4-4-3 4',
  edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z',
  trash: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v5M14 11v5',
}

export function Icon({ name, size = 18 }: { name: keyof typeof paths, size?: number }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[name]} />
    </svg>
  )
}
