"""
AST Parser Utilities

Utilities for parsing and analyzing Abstract Syntax Trees
from source code using Tree-sitter.
"""

from typing import Dict, Any, List, Optional
from pathlib import Path

try:
    import tree_sitter
    from tree_sitter import Language, Parser, Node
except ImportError:
    raise ImportError(
        "tree-sitter is required. Install with: pip install tree-sitter tree-sitter-languages"
    )


class ASTParser:
    """
    Parser for analyzing source code ASTs using Tree-sitter.

    Provides utilities for extracting semantic information
    from parsed code including functions, classes, and imports.
    """

    def __init__(self, language_dir: Optional[Path] = None):
        """
        Initialize the AST parser.

        Args:
            language_dir: Directory containing compiled tree-sitter language libraries
        """
        self.language_dir = language_dir
        self.languages: Dict[str, Language] = {}
        self.parsers: Dict[str, Parser] = {}

        # Language mappings for tree-sitter
        self.language_map = {
            "python": "python",
            "javascript": "javascript",
            "typescript": "typescript",
            "tsx": "tsx",
            "jsx": "jsx",
            "go": "go",
            "rust": "rust",
            "java": "java",
            "c": "c",
            "cpp": "cpp",
            "c_sharp": "c_sharp",
            "php": "php",
            "ruby": "ruby",
            "swift": "swift",
            "kotlin": "kotlin",
            "scala": "scala",
        }

    def _get_language(self, language_name: str) -> Language:
        """
        Get or load a tree-sitter language.

        Args:
            language_name: Name of the programming language

        Returns:
            tree-sitter Language object

        Raises:
            ValueError: If language is not supported
        """
        if language_name in self.languages:
            return self.languages[language_name]

        # Try to import from tree-sitter-languages package
        try:
            import tree_sitter_languages

            lang_map = {
                "python": "python",
                "javascript": "javascript",
                "typescript": "typescript",
                "tsx": "tsx",
                "jsx": "jsx",
                "go": "go",
                "rust": "rust",
                "java": "java",
                "c": "c",
                "cpp": "cpp",
                "c_sharp": "c_sharp",
                "php": "php",
                "ruby": "ruby",
            }

            module_name = lang_map.get(language_name)
            if module_name:
                language = getattr(tree_sitter_languages, f"get_language")()
                self.languages[language_name] = language
                return language
        except (ImportError, AttributeError):
            pass

        # Fallback to loading from language directory
        if self.language_dir:
            lang_path = self.language_dir / f"{language_name}.so"
            if lang_path.exists():
                language = Language(str(lang_path))
                self.languages[language_name] = language
                return language

        raise ValueError(f"Unsupported language: {language_name}")

    def _get_parser(self, language_name: str) -> Parser:
        """
        Get or create a parser for the given language.

        Args:
            language_name: Name of the programming language

        Returns:
            tree-sitter Parser object
        """
        if language_name not in self.parsers:
            parser = Parser()
            language = self._get_language(language_name)
            parser.set_language(language)
            self.parsers[language_name] = parser

        return self.parsers[language_name]

    def parse(self, code: str, language: str) -> Node:
        """
        Parse source code into an AST.

        Args:
            code: Source code string
            language: Programming language name

        Returns:
            tree-sitter root Node
        """
        parser = self._get_parser(language)
        tree = parser.parse(bytes(code, "utf8"))
        return tree.root_node

    def extract_functions(
        self,
        node: Node,
        source_code: bytes,
        results: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Extract function definitions from AST.

        Args:
            node: tree-sitter Node
            source_code: Source code as bytes
            results: Accumulated results (for recursion)

        Returns:
            List of function metadata
        """
        if results is None:
            results = []

        # Language-specific function node types
        function_types = {
            "python": ["function_definition", "async_function_definition"],
            "javascript": ["function_declaration", "function_expression", "method_definition"],
            "typescript": ["function_declaration", "function_expression", "method_definition"],
            "go": ["function_declaration", "method_declaration"],
            "rust": ["function_item", "associated_item"],
            "java": ["method_declaration"],
            "c": ["function_definition"],
            "cpp": ["function_definition"],
        }

        # Get current language from parser
        lang = next(iter(self.parsers.keys()), "python")
        func_types = function_types.get(lang, ["function_definition"])

        if node.type in func_types:
            func_info = self._extract_function_info(node, source_code)
            if func_info:
                results.append(func_info)

        # Recursively check children
        for child in node.children:
            self.extract_functions(child, source_code, results)

        return results

    def _extract_function_info(
        self,
        node: Node,
        source_code: bytes
    ) -> Optional[Dict[str, Any]]:
        """
        Extract detailed information about a function.

        Args:
            node: Function definition node
            source_code: Source code as bytes

        Returns:
            Function metadata dictionary
        """
        name = None
        parameters = []

        # Extract function name (language-specific)
        for child in node.children:
            if child.type == "identifier":
                name = child.text.decode("utf8")
            elif child.type == "parameters":
                parameters = self._extract_parameters(child, source_code)

        if not name:
            # Try to find name differently for some languages
            if "name" in dir(node):
                name_node = node.child_by_field_name("name")
                if name_node:
                    name = name_node.text.decode("utf8")

        return {
            "type": "function",
            "name": name or "<anonymous>",
            "start_line": node.start_point[0] + 1,  # Convert to 1-indexed
            "end_line": node.end_point[0] + 1,
            "start_byte": node.start_byte,
            "end_byte": node.end_byte,
            "parameters": parameters,
            "node_type": node.type,
        }

    def _extract_parameters(
        self,
        params_node: Node,
        source_code: bytes
    ) -> List[str]:
        """
        Extract parameter names from a parameters node.

        Args:
            params_node: Parameters node
            source_code: Source code as bytes

        Returns:
            List of parameter names
        """
        parameters = []

        for child in params_node.children:
            if child.type == "identifier":
                parameters.append(child.text.decode("utf8"))
            elif child.type == "typed_parameter":
                # Python 3 type annotations
                for subchild in child.children:
                    if subchild.type == "identifier":
                        parameters.append(subchild.text.decode("utf8"))
            elif child.type == "parameter":
                # Go, Rust, etc.
                name_node = child.child_by_field_name("name")
                if name_node and name_node.type == "identifier":
                    parameters.append(name_node.text.decode("utf8"))

        return parameters

    def extract_classes(
        self,
        node: Node,
        source_code: bytes,
        results: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Extract class definitions from AST.

        Args:
            node: tree-sitter Node
            source_code: Source code as bytes
            results: Accumulated results (for recursion)

        Returns:
            List of class metadata
        """
        if results is None:
            results = []

        # Language-specific class node types
        class_types = {
            "python": ["class_definition"],
            "javascript": ["class_declaration", "class_expression"],
            "typescript": ["class_declaration", "class_expression", "interface_declaration"],
            "go": ["type_declaration"],  # For structs
            "rust": ["impl_item", "struct_item", "enum_item"],
            "java": ["class_declaration", "interface_declaration", "enum_declaration"],
            "c": ["struct_specifier"],  # C structs
            "cpp": ["class_specifier", "struct_specifier"],
        }

        # Get current language from parser
        lang = next(iter(self.parsers.keys()), "python")
        cls_types = class_types.get(lang, ["class_definition"])

        if node.type in cls_types:
            class_info = self._extract_class_info(node, source_code)
            if class_info:
                results.append(class_info)

        # Recursively check children
        for child in node.children:
            self.extract_classes(child, source_code, results)

        return results

    def _extract_class_info(
        self,
        node: Node,
        source_code: bytes
    ) -> Optional[Dict[str, Any]]:
        """
        Extract detailed information about a class.

        Args:
            node: Class definition node
            source_code: Source code as bytes

        Returns:
            Class metadata dictionary
        """
        name = None
        bases = []
        methods = []

        # Extract class name
        name_node = node.child_by_field_name("name")
        if name_node:
            name = name_node.text.decode("utf8")

        # Extract base classes (inheritance)
        for child in node.children:
            if child.type == "argument_list":
                for subchild in child.children:
                    if subchild.type == "identifier" or subchild.type == "type_identifier":
                        bases.append(subchild.text.decode("utf8"))

        # Extract methods (nested function definitions)
        for child in node.children:
            if "function" in child.type or child.type == "decorated_definition":
                # For Python decorated functions
                if child.children:
                    for subchild in child.children:
                        if "function" in subchild.type:
                            method_info = self._extract_function_info(subchild, source_code)
                            if method_info:
                                methods.append(method_info["name"])
            elif "function" in child.type or "method" in child.type:
                method_info = self._extract_function_info(child, source_code)
                if method_info:
                    methods.append(method_info["name"])

        return {
            "type": "class",
            "name": name or "<anonymous>",
            "start_line": node.start_point[0] + 1,
            "end_line": node.end_point[0] + 1,
            "start_byte": node.start_byte,
            "end_byte": node.end_byte,
            "bases": bases,
            "methods": methods,
            "node_type": node.type,
        }

    def extract_imports(
        self,
        node: Node,
        source_code: bytes,
        results: Optional[List[str]] = None
    ) -> List[str]:
        """
        Extract import statements from AST.

        Args:
            node: tree-sitter Node
            source_code: Source code as bytes
            results: Accumulated results (for recursion)

        Returns:
            List of imported module names
        """
        if results is None:
            results = []

        # Language-specific import node types
        import_types = {
            "python": ["import_statement", "import_from_statement", "future_import_statement"],
            "javascript": ["import_statement", "require"],
            "typescript": ["import_statement", "require"],
            "go": ["import_declaration"],
            "rust": ["use_declaration"],
            "java": ["import_declaration"],
        }

        # Get current language
        lang = next(iter(self.parsers.keys()), "python")
        imp_types = import_types.get(lang, ["import_statement"])

        if node.type in imp_types:
            import_text = node.text.decode("utf8").strip()
            results.append(import_text)

        # Recursively check children
        for child in node.children:
            self.extract_imports(child, source_code, results)

        return results

    def get_node_at_line(
        self,
        node: Node,
        line_number: int
    ) -> Optional[Node]:
        """
        Find the AST node at a specific line number.

        Args:
            node: tree-sitter Node to search from
            line_number: Line number (1-indexed)

        Returns:
            Node at the line or None if not found
        """
        # Convert to 0-indexed for comparison
        target_line = line_number - 1

        # Check if this node contains the line
        if node.start_point[0] <= target_line <= node.end_point[0]:
            # Try to find a more specific child node
            for child in node.children:
                result = self.get_node_at_line(child, line_number)
                if result:
                    return result
            return node

        return None

    def get_node_text(
        self,
        node: Node,
        source_code: str
    ) -> str:
        """
        Extract source text for an AST node.

        Args:
            node: tree-sitter Node
            source_code: Full source code

        Returns:
            Source text for the node
        """
        return source_code[node.start_byte:node.end_byte]

    def traverse_tree(
        self,
        node: Node,
        callback: callable,
        source_code: Optional[bytes] = None
    ) -> None:
        """
        Traverse the AST and apply a callback function to each node.

        Args:
            node: tree-sitter Node to traverse from
            callback: Function to call for each node
            source_code: Optional source code as bytes
        """
        callback(node, source_code)

        for child in node.children:
            self.traverse_tree(child, callback, source_code)
