export const ComparisonOperator = {
    EQUAL               : "eq",
    NOT_EQUAL           : "neq",
    LESS_THAN           : "lt",
    GREATER_THAN        : "gt",
    LESS_OR_EQUAL       : "lte",
    GREATER_OR_EQUAL    : "gte",
} as const;

export const LogicalOperator = {
    AND : "and",
    OR  : "or",
    NOT : "not",
} as const;


export type ComparisonOperatorType  = typeof ComparisonOperator[keyof typeof ComparisonOperator];
export type LogicalOperatorType     = typeof LogicalOperator[keyof typeof LogicalOperator];

export interface FilterOperationParams {
    column:     string;
    operator:   ComparisonOperatorType;
    value:      any;
}

export interface GroupByOperationParams {
    columns:        string[];
    aggregations:   Record<string, string>;
}

export interface SortOperationParams {
    columns:    string[];
    descending: boolean;
}

export type ConcatOperatorParams = {};

export interface CreateChartOperationParams {
    chart: object;
}