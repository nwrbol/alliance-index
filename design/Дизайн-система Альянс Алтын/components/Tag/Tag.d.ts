type Node = any;
export interface TagProps {
  /** default = outline pill (site .tab--default) · inverted = white outline on dark · dark/ghost/yellow/orange/soft = filled chips (Figma) */
  variant?: 'default' | 'inverted' | 'dark' | 'ghost' | 'yellow' | 'orange' | 'soft';
  /** selected state (filled #222 / white) */
  active?: boolean;
  /** makes it a <button> */
  onClick?: (e: any) => void;
  href?: string;
  as?: string;
  className?: string;
  children?: Node;
  [key: string]: any;
}
export declare function Tag(props: TagProps): Node;
