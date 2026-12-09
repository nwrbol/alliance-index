type Node = any;
export interface CrossGridProps {
  /** desktop columns (site: 6; mobile always 2) */
  columns?: number;
  /** cross colour for all cells: gray for link cards (turns orange on hover), orange for static fact blocks */
  crossColor?: 'gray' | 'orange' | 'white' | 'black';
  /** CSS length for cell min-height (default 12.5rem) */
  minHeight?: string;
  className?: string;
  children?: Node;
  [key: string]: any;
}
export declare function CrossGrid(props: CrossGridProps): Node;
export interface CrossGridItemProps {
  /** columns to span (site: 2 = card, 4 = wide) */
  span?: number;
  /** hover turns this cell's lines and crosses orange */
  interactive?: boolean;
  href?: string;
  crossColor?: 'gray' | 'orange' | 'white' | 'black';
  /** pad colour behind the crosses — match the section background */
  crossBg?: 'white' | 'transparent' | 'inherit' | 'surface' | 'dark';
  className?: string;
  children?: Node;
  [key: string]: any;
}
export declare function CrossGridItem(props: CrossGridItemProps): Node;
