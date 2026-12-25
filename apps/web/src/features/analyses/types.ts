import type { 
  ConcatOperatorParams,
  CreateChartOperationParams, 
  FilterOperationParams, 
  GroupByOperationParams, 
  SortOperationParams 
} from "./operations/types";

export type OperationType =
  | "filter"
  | "group_by"
  | "sort"
  | "concat"
  | "create_chart";

export type OperationParameters =
  | FilterOperationParams
  | GroupByOperationParams
  | SortOperationParams
  | ConcatOperatorParams
  | CreateChartOperationParams;

export interface PipelineNodeData extends Record<string, unknown> {
  label: string;
  operationType: OperationType;
  parameters: OperationParameters;
}

export interface PipelineDraft {
  id: string;
  name: string;
  dataset: {
    name: string;
    source: string;
  };
}