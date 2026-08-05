import ast
import json
from llm_review import generate_review


def read_file(path):
    with open(path, "r") as file:
        return file.read()

def ast_to_string(node):

    if node is None:
        return ""

    if isinstance(node, ast.Constant):
        return str(node.value)

    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        return (
            ast_to_string(node.value)
            + "."
            + node.attr
        )

    if isinstance(node, ast.Call):

        args = [
            ast_to_string(arg)
            for arg in node.args
        ]

        return (
            ast_to_string(node.func)
            + "("
            + ", ".join(args)
            + ")"
        )

    if isinstance(node, ast.Compare):

        operators = {
            ast.Gt: ">",
            ast.GtE: ">=",
            ast.Lt: "<",
            ast.LtE: "<=",
            ast.Eq: "=="
        }

        return (
            ast_to_string(node.left)
            + " "
            + operators.get(
                type(node.ops[0]),
                "?"
            )
            + " "
            + ast_to_string(node.comparators[0])
        )

    return str(node)

def extract_operations(code):

    tree = ast.parse(code)

    operations = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Call):

            if isinstance(node.func, ast.Attribute):

                method_name = ast_to_string(node.func)

                operations.append(
                    {
                        "method": method_name,
                        "arguments": (
                            [
                                ast_to_string(arg)
                                for arg in node.args
                            ]
                            +
                            [
                                f"{keyword.arg}={ast_to_string(keyword.value)}"
                                for keyword in node.keywords
                            ]
                        )
                    }
                )

    return operations

def compare(old_ops, new_ops):

    changes = []

    if old_ops != new_ops:

        changes.append(
            {
                "old_operations": old_ops,
                "new_operations": new_ops
            }
        )

    return changes

def generate_report(old_file,new_file):

    old_code = read_file(old_file)
    new_code = read_file(new_file)

    report = generate_report(old_code, new_code)

    old_ops = extract_operations(old_code)
    new_ops = extract_operations(new_code)

    #print("OLD:")
    #print(old_ops)
    #print("NEW:")
    #print(new_ops)

    return {
        "changes": compare(
            old_ops,
            new_ops
        )
    }


if __name__ == "__main__":

    old_file = r"C:\Users\vishnup\Desktop\Vishnu\Code\Code Checker\Test9\old_version.py"
    new_file = r"C:\Users\vishnup\Desktop\Vishnu\Code\Code Checker\Test9\new_version.py"

    report = generate_report(
        old_file,
        new_file
    )

    '''print(
    json.dumps(
        report,
        indent=4
    )
)'''

    review = generate_review(report)

    print("\n\nAI REVIEW")
    print("----------------")
    print(review)