"""
Модуль самопроверки кода
Запускает статический анализ и линтеры для Python и JavaScript кода
"""

import ast
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple, Optional


class CodeValidator:
    """Валидатор кода для Python и JavaScript"""
    
    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.errors: List[Dict] = []
        self.warnings: List[Dict] = []
        
    def validate_all(self) -> Tuple[bool, List[Dict], List[Dict]]:
        """
        Проверить весь проект
        Returns: (success, errors, warnings)
        """
        self.errors = []
        self.warnings = []
        
        # Проверка Python файлов
        py_files = list(self.project_path.rglob("*.py"))
        for py_file in py_files:
            if "__pycache__" in str(py_file):
                continue
            self._validate_python_file(py_file)
        
        # Проверка JavaScript файлов
        js_files = list(self.project_path.rglob("*.js"))
        for js_file in js_files:
            if "node_modules" in str(js_file):
                continue
            self._validate_javascript_file(js_file)
        
        # Проверка HTML файлов на базовые ошибки
        html_files = list(self.project_path.rglob("*.html"))
        for html_file in html_files:
            self._validate_html_file(html_file)
        
        success = len(self.errors) == 0
        return success, self.errors, self.warnings
    
    def _validate_python_file(self, file_path: Path):
        """Проверка Python файла"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 1. Синтаксическая проверка через AST
            try:
                ast.parse(content)
            except SyntaxError as e:
                self.errors.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': e.lineno or 0,
                    'type': 'syntax_error',
                    'message': f"Syntax error: {e.msg}",
                    'code_snippet': self._get_line(content, e.lineno)
                })
                return  # Дальше не проверяем если синтаксическая ошибка
            
            # 2. Проверка импортов
            self._check_python_imports(content, file_path)
            
            # 3. Проверка на очевидные ошибки
            self._check_python_common_issues(content, file_path)
            
        except Exception as e:
            self.errors.append({
                'file': str(file_path.relative_to(self.project_path)),
                'line': 0,
                'type': 'read_error',
                'message': f"Cannot read file: {str(e)}",
                'code_snippet': ''
            })
    
    def _check_python_imports(self, content: str, file_path: Path):
        """Проверка импортов на наличие очевидных проблем"""
        # Ищем импорты несуществующих модулей (базовая эвристика)
        import_pattern = r'^(?:from|import)\s+([\w.]+)'
        imports = re.findall(import_pattern, content, re.MULTILINE)
        
        # Стандартные модули которые точно существуют
        std_modules = {
            'os', 'sys', 're', 'json', 'ast', 'pathlib', 'typing',
            'datetime', 'collections', 'itertools', 'functools',
            'fastapi', 'uvicorn', 'pydantic', 'httpx', 'requests'
        }
        
        for imp in imports:
            base_module = imp.split('.')[0]
            # Пропускаем относительные импорты и локальные модули
            if base_module not in std_modules and not imp.startswith('.'):
                # Это может быть ошибкой, но добавляем как warning
                self.warnings.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': 0,
                    'type': 'import_warning',
                    'message': f"Import '{imp}' may not be installed",
                    'code_snippet': f"import {imp}"
                })
    
    def _check_python_common_issues(self, content: str, file_path: Path):
        """Проверка на распространённые ошибки"""
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Проверка на незакрытые строки
            if line.count('"') % 2 != 0 and line.count("'") % 2 != 0:
                # Может быть многострочная строка, пропускаем
                if '"""' not in line and "'''" not in line:
                    self.warnings.append({
                        'file': str(file_path.relative_to(self.project_path)),
                        'line': i,
                        'type': 'unclosed_string',
                        'message': "Possible unclosed string literal",
                        'code_snippet': line.strip()
                    })
            
            # Проверка на отступы (смешанные табы и пробелы)
            if '\t' in line and ' ' in line[:len(line) - len(line.lstrip())]:
                self.errors.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': i,
                    'type': 'mixed_indentation',
                    'message': "Mixed tabs and spaces in indentation",
                    'code_snippet': line.strip()
                })
    
    def _validate_javascript_file(self, file_path: Path):
        """Проверка JavaScript файла"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 1. Базовая проверка синтаксиса через node
            if self._has_node():
                self._check_js_with_node(content, file_path)
            else:
                # Fallback: базовая проверка без node
                self._check_js_basic(content, file_path)
            
            # 2. Проверка на очевидные ошибки
            self._check_js_common_issues(content, file_path)
            
        except Exception as e:
            self.errors.append({
                'file': str(file_path.relative_to(self.project_path)),
                'line': 0,
                'type': 'read_error',
                'message': f"Cannot read file: {str(e)}",
                'code_snippet': ''
            })
    
    def _has_node(self) -> bool:
        """Проверка наличия Node.js"""
        try:
            result = subprocess.run(
                ['node', '--version'],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except:
            return False
    
    def _check_js_with_node(self, content: str, file_path: Path):
        """Проверка JS через Node.js"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False) as f:
            f.write(content)
            temp_path = f.name
        
        try:
            # Используем node --check для проверки синтаксиса
            result = subprocess.run(
                ['node', '--check', temp_path],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                # Парсим ошибку из stderr
                error_msg = result.stderr
                line_match = re.search(r':(\d+):', error_msg)
                line_num = int(line_match.group(1)) if line_match else 0
                
                self.errors.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': line_num,
                    'type': 'syntax_error',
                    'message': f"JavaScript syntax error: {error_msg.strip()}",
                    'code_snippet': self._get_line(content, line_num)
                })
        except subprocess.TimeoutExpired:
            self.warnings.append({
                'file': str(file_path.relative_to(self.project_path)),
                'line': 0,
                'type': 'timeout',
                'message': "JavaScript validation timed out",
                'code_snippet': ''
            })
        finally:
            os.unlink(temp_path)
    
    def _check_js_basic(self, content: str, file_path: Path):
        """Базовая проверка JS без Node.js"""
        # Проверка на незакрытые скобки
        brackets = {'(': ')', '[': ']', '{': '}'}
        stack = []
        
        for i, char in enumerate(content):
            if char in brackets:
                stack.append((char, i))
            elif char in brackets.values():
                if not stack:
                    self.errors.append({
                        'file': str(file_path.relative_to(self.project_path)),
                        'line': content[:i].count('\n') + 1,
                        'type': 'unmatched_bracket',
                        'message': f"Unmatched closing bracket '{char}'",
                        'code_snippet': content[max(0, i-20):i+20]
                    })
                else:
                    last_open, _ = stack.pop()
                    if brackets[last_open] != char:
                        self.errors.append({
                            'file': str(file_path.relative_to(self.project_path)),
                            'line': content[:i].count('\n') + 1,
                            'type': 'mismatched_bracket',
                            'message': f"Mismatched bracket: expected '{brackets[last_open]}' but got '{char}'",
                            'code_snippet': content[max(0, i-20):i+20]
                        })
        
        if stack:
            last_open, pos = stack[-1]
            self.errors.append({
                'file': str(file_path.relative_to(self.project_path)),
                'line': content[:pos].count('\n') + 1,
                'type': 'unclosed_bracket',
                'message': f"Unclosed bracket '{last_open}'",
                'code_snippet': content[max(0, pos-20):pos+20]
            })
    
    def _check_js_common_issues(self, content: str, file_path: Path):
        """Проверка на распространённые ошибки в JS"""
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Пропускаем комментарии
            if line.strip().startswith('//') or line.strip().startswith('/*'):
                continue
            
            # Проверка на использование var вместо let/const (warning)
            if re.search(r'\bvar\s+\w+', line):
                self.warnings.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': i,
                    'type': 'var_usage',
                    'message': "Consider using 'let' or 'const' instead of 'var'",
                    'code_snippet': line.strip()
                })
            
            # Проверка на незакрытые строки
            if line.count('"') % 2 != 0 and line.count("'") % 2 != 0 and line.count('`') % 2 != 0:
                self.warnings.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': i,
                    'type': 'unclosed_string',
                    'message': "Possible unclosed string literal",
                    'code_snippet': line.strip()
                })
    
    def _validate_html_file(self, file_path: Path):
        """Базовая проверка HTML файла"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Проверка на наличие основных тегов
            if '<!DOCTYPE html>' not in content and '<html' not in content:
                self.warnings.append({
                    'file': str(file_path.relative_to(self.project_path)),
                    'line': 1,
                    'type': 'missing_doctype',
                    'message': "Missing DOCTYPE declaration or html tag",
                    'code_snippet': content[:100]
                })
            
            # Проверка на незакрытые теги (базовая)
            tags_without_closing = ['<div', '<span', '<p', '<ul', '<li']
            for tag in tags_without_closing:
                open_count = content.count(tag)
                # Грубая проверка - не учитывает вложенность
                close_tag = tag.replace('<', '</') + '>'
                # Это очень упрощённая проверка, поэтому только warning
                if open_count > 5:  # Если много открытых тегов
                    self.warnings.append({
                        'file': str(file_path.relative_to(self.project_path)),
                        'line': 0,
                        'type': 'potential_unclosed_tags',
                        'message': f"Many '{tag}' tags found, ensure they are properly closed",
                        'code_snippet': ''
                    })
                    
        except Exception as e:
            self.errors.append({
                'file': str(file_path.relative_to(self.project_path)),
                'line': 0,
                'type': 'read_error',
                'message': f"Cannot read HTML file: {str(e)}",
                'code_snippet': ''
            })
    
    def _get_line(self, content: str, line_num: Optional[int]) -> str:
        """Получить строку кода по номеру"""
        if not line_num or line_num < 1:
            return ''
        lines = content.split('\n')
        if line_num > len(lines):
            return ''
        return lines[line_num - 1].strip()
    
    def get_summary(self) -> str:
        summary = []
        
        if self.errors:
            summary.append(f"[ERRORS] {len(self.errors)}")
            for err in self.errors[:3]:
                summary.append(f"  - {err['file']}:{err['line']} - {err['message']}")
            if len(self.errors) > 3:
                summary.append(f"  ... and {len(self.errors) - 3} more errors")
        
        if self.warnings:
            summary.append(f"[WARNINGS] {len(self.warnings)}")
            for warn in self.warnings[:3]:
                summary.append(f"  - {warn['file']}:{warn['line']} - {warn['message']}")
            if len(self.warnings) > 3:
                summary.append(f"  ... and {len(self.warnings) - 3} more warnings")
        
        if not self.errors and not self.warnings:
            summary.append("[OK] All files passed validation!")
        
        return '\n'.join(summary)
