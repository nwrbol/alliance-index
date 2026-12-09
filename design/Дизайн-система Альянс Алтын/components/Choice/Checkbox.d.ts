type Node = any;
export interface CheckboxProps {
  label?: Node;
  checked?: boolean;
  defaultChecked?: boolean;
  disabled?: boolean;
  required?: boolean;
  name?: string;
  value?: string;
  onChange?: (e: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function Checkbox(props: CheckboxProps): Node;
