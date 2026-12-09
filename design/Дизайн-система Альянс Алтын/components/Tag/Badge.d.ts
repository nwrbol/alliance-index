type Node = any;
export interface BadgeProps {
  /** norma #00948D / avariya #E22D00 (brandbook signals) · success #00A53D · error #E82D37 · info #0073FF · pending / review / open = #FFECC5 with dark-orange text · neutral / done = grey */
  status?: 'norma' | 'avariya' | 'success' | 'error' | 'info' | 'pending' | 'review' | 'open' | 'done' | 'neutral';
  dot?: boolean;
  className?: string;
  /** defaults to the Russian label for the status */
  children?: Node;
  [key: string]: any;
}
export declare function Badge(props: BadgeProps): Node;
