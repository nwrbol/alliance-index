type Node = any;
export interface TabItem { value: string; label: Node }
export interface TabsProps {
  items: Array<string | TabItem>;
  /** controlled value */
  value?: string;
  /** uncontrolled initial value (defaults to first item) */
  defaultValue?: string;
  onChange?: (value: string) => void;
  /** pill = black active chip · underline = orange underline rule */
  variant?: 'pill' | 'underline';
  onDark?: boolean;
  className?: string;
  [key: string]: any;
}
export declare function Tabs(props: TabsProps): Node;
