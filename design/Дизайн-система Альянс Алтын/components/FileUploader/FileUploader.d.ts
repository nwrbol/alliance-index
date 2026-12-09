type Node = any;
export interface FileUploaderProps {
  /** title while empty (default "Прикрепить файл") */
  label?: string;
  /** hint under the title (default file types + limit) */
  hint?: string;
  accept?: string;
  multiple?: boolean;
  /** true = red border; string = red border + message */
  error?: boolean | string;
  /** receives File (or File[] when multiple) */
  onChange?: (file: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function FileUploader(props: FileUploaderProps): Node;
