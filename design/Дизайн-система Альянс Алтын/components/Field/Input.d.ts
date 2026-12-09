type Node = any;
export interface InputProps {
  label?: string;
  /** grey helper text under the field */
  helper?: string;
  /** true = red state; string = red state + message replaces helper */
  error?: boolean | string;
  id?: string;
  placeholder?: string;
  value?: string;
  defaultValue?: string;
  type?: string;
  disabled?: boolean;
  required?: boolean;
  onChange?: (e: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function Input(props: InputProps): Node;
