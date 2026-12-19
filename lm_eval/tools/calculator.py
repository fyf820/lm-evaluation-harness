from __future__ import annotations

import ast
import math
import operator
from typing import Any

from .base import Tool, ToolError, ToolResult


_ALLOWED_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_ALLOWED_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_ALLOWED_NAMES = {
    name: getattr(math, name)
    for name in ("pi", "e", "sqrt", "log", "log10", "sin", "cos", "tan", "fabs")
}
_ALLOWED_FUNCS = {k: v for k, v in _ALLOWED_NAMES.items() if callable(v)}
_ALLOWED_CONSTS = {k: v for k, v in _ALLOWED_NAMES.items() if not callable(v)}


class CalculatorTool(Tool):
    """Safe arithmetic evaluator (no names, attributes, or function calls except a small allowlist)."""

    name = "calculator"
    description = "Evaluate a basic arithmetic expression safely."

    max_expr_len = 200
    max_pow_abs = 10

    def run(self, input_data: Any) -> ToolResult:
        try:
            expr = self._coerce_expr(input_data)
        except ToolError as e:
            return ToolResult(ok=False, output=None, error=str(e), meta={})
        try:
            if len(expr) > self.max_expr_len:
                raise ToolError(f"expression too long (>{self.max_expr_len} chars)")
            node = ast.parse(expr, mode="eval")
            value = self._eval_node(node.body)
            if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                raise ToolError("result is not finite")
            return ToolResult(ok=True, output=value, meta={"expression": expr})
        except ToolError as e:
            return ToolResult(ok=False, output=None, error=str(e), meta={"expression": expr})
        except Exception as e:
            return ToolResult(ok=False, output=None, error=f"invalid expression: {e}", meta={"expression": expr})

    def _coerce_expr(self, input_data: Any) -> str:
        if isinstance(input_data, str):
            expr = input_data.strip()
        elif isinstance(input_data, dict) and "expression" in input_data:
            expr = str(input_data["expression"]).strip()
        else:
            raise ToolError("calculator input must be a string or {'expression': ...}")
        if not expr:
            raise ToolError("expression is empty")
        return expr

    def _eval_node(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in _ALLOWED_BIN_OPS:
                raise ToolError(f"operator not allowed: {op_type.__name__}")
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            if op_type is ast.Pow:
                if abs(float(right)) > self.max_pow_abs:
                    raise ToolError("exponent too large")
            return _ALLOWED_BIN_OPS[op_type](left, right)
        if isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            if op_type not in _ALLOWED_UNARY_OPS:
                raise ToolError(f"unary operator not allowed: {op_type.__name__}")
            return _ALLOWED_UNARY_OPS[op_type](self._eval_node(node.operand))
        if isinstance(node, ast.Name):
            if node.id in _ALLOWED_CONSTS:
                return _ALLOWED_CONSTS[node.id]
            raise ToolError(f"name not allowed: {node.id}")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
                raise ToolError("function call not allowed")
            if node.keywords:
                raise ToolError("keyword args not allowed")
            args = [self._eval_node(a) for a in node.args]
            return _ALLOWED_FUNCS[node.func.id](*args)
        if isinstance(node, ast.Expression):
            return self._eval_node(node.body)

        # Disallow everything else (names, calls, attrs, subscripts, comprehensions, etc.)
        raise ToolError(f"expression node not allowed: {type(node).__name__}")
