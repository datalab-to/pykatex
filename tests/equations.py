"""
Comprehensive test equations for KaTeX validation.

These equations are organized by category to ensure thorough testing
of all KaTeX features.
"""

# Valid equations that should pass KaTeX validation
VALID_EQUATIONS = {
    "basic_arithmetic": [
        "1 + 1 = 2",
        "a - b",
        "x \\cdot y",
        "a \\times b",
        "\\frac{a}{b}",
        "a / b",
        "x = y",
        "-5",
        "+3",
    ],
    "superscripts_subscripts": [
        "x^2",
        "x_i",
        "x^{n+1}",
        "x_{i,j}",
        "a^{b^c}",
        "x_1^2",
        "a_{i_j}",
        "e^{i\\pi}",
        "2^{10}",
        "x^{-1}",
    ],
    "fractions": [
        "\\frac{1}{2}",
        "\\frac{a+b}{c+d}",
        "\\frac{x^2}{y^2}",
        "\\dfrac{1}{x}",
        "\\tfrac{1}{2}",
        "\\frac{\\frac{a}{b}}{c}",
        "\\cfrac{1}{1+\\cfrac{1}{2}}",
        "\\frac{d}{dx}f(x)",
    ],
    "greek_letters": [
        "\\alpha",
        "\\beta",
        "\\gamma",
        "\\delta",
        "\\epsilon",
        "\\varepsilon",
        "\\zeta",
        "\\eta",
        "\\theta",
        "\\vartheta",
        "\\iota",
        "\\kappa",
        "\\lambda",
        "\\mu",
        "\\nu",
        "\\xi",
        "\\pi",
        "\\rho",
        "\\sigma",
        "\\tau",
        "\\upsilon",
        "\\phi",
        "\\varphi",
        "\\chi",
        "\\psi",
        "\\omega",
        "\\Gamma",
        "\\Delta",
        "\\Theta",
        "\\Lambda",
        "\\Xi",
        "\\Pi",
        "\\Sigma",
        "\\Phi",
        "\\Psi",
        "\\Omega",
    ],
    "roots": [
        "\\sqrt{2}",
        "\\sqrt{x+y}",
        "\\sqrt[3]{8}",
        "\\sqrt[n]{x}",
        "\\sqrt{\\sqrt{x}}",
    ],
    "sums_products_integrals": [
        "\\sum_{i=1}^{n} i",
        "\\sum_{k=0}^{\\infty} a_k",
        "\\prod_{i=1}^{n} x_i",
        "\\int_0^1 f(x)\\,dx",
        "\\int_{-\\infty}^{\\infty} e^{-x^2}\\,dx",
        "\\iint_D f(x,y)\\,dA",
        "\\iiint_V f\\,dV",
        "\\oint_C \\vec{F}\\cdot d\\vec{r}",
        "\\lim_{x \\to 0} \\frac{\\sin x}{x}",
        "\\lim_{n\\to\\infty} a_n",
    ],
    "big_operators": [
        "\\bigcup_{i=1}^n A_i",
        "\\bigcap_{i=1}^n A_i",
        "\\bigoplus_{i=1}^n V_i",
        "\\bigotimes_{i=1}^n W_i",
        "\\coprod_{i=1}^n G_i",
    ],
    "relations": [
        "a < b",
        "a > b",
        "a \\leq b",
        "a \\geq b",
        "a \\neq b",
        "a \\approx b",
        "a \\equiv b",
        "a \\sim b",
        "a \\simeq b",
        "a \\cong b",
        "a \\ll b",
        "a \\gg b",
        "a \\propto b",
        "a \\perp b",
        "a \\parallel b",
        "a \\subset b",
        "a \\supset b",
        "a \\subseteq b",
        "a \\supseteq b",
        "a \\in A",
        "a \\notin A",
        "A \\ni a",
    ],
    "arrows": [
        "\\rightarrow",
        "\\leftarrow",
        "\\leftrightarrow",
        "\\Rightarrow",
        "\\Leftarrow",
        "\\Leftrightarrow",
        "\\longrightarrow",
        "\\longleftarrow",
        "\\Longrightarrow",
        "\\Longleftarrow",
        "\\mapsto",
        "\\hookrightarrow",
        "\\uparrow",
        "\\downarrow",
        "\\updownarrow",
        "a \\to b",
        "f: A \\to B",
    ],
    "brackets_delimiters": [
        "(a + b)",
        "[a, b]",
        "\\{a, b\\}",
        "\\langle a, b \\rangle",
        "\\lfloor x \\rfloor",
        "\\lceil x \\rceil",
        "|x|",
        "\\|x\\|",
        "\\left( \\frac{a}{b} \\right)",
        "\\left[ \\frac{a}{b} \\right]",
        "\\left\\{ \\frac{a}{b} \\right\\}",
        "\\left| \\frac{a}{b} \\right|",
        "\\left\\| \\frac{a}{b} \\right\\|",
    ],
    "accents_decorations": [
        "\\hat{a}",
        "\\check{a}",
        "\\tilde{a}",
        "\\acute{a}",
        "\\grave{a}",
        "\\dot{a}",
        "\\ddot{a}",
        "\\breve{a}",
        "\\bar{a}",
        "\\vec{a}",
        "\\widehat{abc}",
        "\\widetilde{abc}",
        "\\overline{abc}",
        "\\underline{abc}",
        "\\overbrace{a+b+c}",
        "\\underbrace{a+b+c}",
        "\\overrightarrow{AB}",
        "\\overleftarrow{AB}",
    ],
    "functions": [
        "\\sin x",
        "\\cos x",
        "\\tan x",
        "\\cot x",
        "\\sec x",
        "\\csc x",
        "\\arcsin x",
        "\\arccos x",
        "\\arctan x",
        "\\sinh x",
        "\\cosh x",
        "\\tanh x",
        "\\log x",
        "\\ln x",
        "\\lg x",
        "\\exp x",
        "\\det A",
        "\\dim V",
        "\\ker T",
        "\\gcd(a, b)",
        "\\max S",
        "\\min S",
        "\\sup S",
        "\\inf S",
        "\\arg z",
        "\\deg p",
        "\\hom(A, B)",
        "\\Pr(A)",
    ],
    "matrices": [
        "\\begin{matrix} a & b \\\\ c & d \\end{matrix}",
        "\\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}",
        "\\begin{bmatrix} a & b \\\\ c & d \\end{bmatrix}",
        "\\begin{vmatrix} a & b \\\\ c & d \\end{vmatrix}",
        "\\begin{Vmatrix} a & b \\\\ c & d \\end{Vmatrix}",
        "\\begin{Bmatrix} a & b \\\\ c & d \\end{Bmatrix}",
        "\\begin{pmatrix} 1 \\\\ 2 \\\\ 3 \\end{pmatrix}",
        "\\begin{bmatrix} 1 & 0 & 0 \\\\ 0 & 1 & 0 \\\\ 0 & 0 & 1 \\end{bmatrix}",
    ],
    "environments": [
        "\\begin{cases} x & \\text{if } x \\geq 0 \\\\ -x & \\text{if } x < 0 \\end{cases}",
        "\\begin{aligned} a &= b + c \\\\ d &= e + f \\end{aligned}",
        "\\begin{gathered} a + b \\\\ c + d \\end{gathered}",
        "\\begin{array}{cc} a & b \\\\ c & d \\end{array}",
        "\\begin{array}{|c|c|} \\hline a & b \\\\ \\hline c & d \\\\ \\hline \\end{array}",
    ],
    "text_and_formatting": [
        "\\text{Hello}",
        "\\textbf{bold}",
        "\\textit{italic}",
        "\\textrm{roman}",
        "\\textsf{sans-serif}",
        "\\texttt{monospace}",
        "\\mathbf{x}",
        "\\mathit{x}",
        "\\mathrm{d}x",
        "\\mathsf{A}",
        "\\mathtt{code}",
        "\\mathcal{L}",
        "\\mathbb{R}",
        "\\mathfrak{g}",
        "\\mathscr{L}",
        "x\\,y",  # thin space
        "x\\:y",  # medium space
        "x\\;y",  # thick space
        "x\\!y",  # negative thin space
        "x\\quad y",
        "x\\qquad y",
    ],
    "special_symbols": [
        "\\infty",
        "\\nabla",
        "\\partial",
        "\\forall",
        "\\exists",
        "\\nexists",
        "\\emptyset",
        "\\varnothing",
        "\\neg",
        "\\land",
        "\\lor",
        "\\top",
        "\\bot",
        "\\vdash",
        "\\models",
        "\\pm",
        "\\mp",
        "\\times",
        "\\div",
        "\\cdot",
        "\\ast",
        "\\star",
        "\\circ",
        "\\bullet",
        "\\oplus",
        "\\ominus",
        "\\otimes",
        "\\oslash",
        "\\odot",
        "\\dagger",
        "\\ddagger",
        "\\aleph",
        "\\beth",
        "\\hbar",
        "\\ell",
        "\\wp",
        "\\Re",
        "\\Im",
        "\\angle",
        "\\triangle",
        "\\square",
        "\\diamond",
        "\\clubsuit",
        "\\diamondsuit",
        "\\heartsuit",
        "\\spadesuit",
    ],
    "physics_common": [
        "E = mc^2",
        "F = ma",
        "\\vec{F} = m\\vec{a}",
        "\\nabla \\cdot \\vec{E} = \\frac{\\rho}{\\epsilon_0}",
        "\\nabla \\times \\vec{B} = \\mu_0 \\vec{J}",
        "i\\hbar\\frac{\\partial}{\\partial t}\\Psi = \\hat{H}\\Psi",
        "\\frac{d^2x}{dt^2} = -\\omega^2 x",
        "\\Delta x \\Delta p \\geq \\frac{\\hbar}{2}",
        "S = k_B \\ln W",
        "PV = nRT",
    ],
    "calculus": [
        "\\frac{dy}{dx}",
        "\\frac{\\partial f}{\\partial x}",
        "\\frac{d^2y}{dx^2}",
        "\\frac{\\partial^2 f}{\\partial x^2}",
        "\\int f(x)\\,dx",
        "\\int_a^b f(x)\\,dx",
        "\\oint \\vec{F}\\cdot d\\vec{r}",
        "\\nabla f",
        "\\nabla \\cdot \\vec{F}",
        "\\nabla \\times \\vec{F}",
        "\\nabla^2 f",
        "\\Delta f",
    ],
    "complex_expressions": [
        "\\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}",
        "e^{i\\theta} = \\cos\\theta + i\\sin\\theta",
        "\\sum_{n=0}^{\\infty} \\frac{x^n}{n!} = e^x",
        "\\prod_{p \\text{ prime}} \\frac{1}{1-p^{-s}} = \\sum_{n=1}^{\\infty} \\frac{1}{n^s}",
        "\\binom{n}{k} = \\frac{n!}{k!(n-k)!}",
        "\\Gamma(z) = \\int_0^{\\infty} t^{z-1} e^{-t}\\,dt",
        "\\zeta(s) = \\sum_{n=1}^{\\infty} \\frac{1}{n^s}",
        "\\int_{-\\infty}^{\\infty} e^{-x^2}\\,dx = \\sqrt{\\pi}",
        "(a+b)^n = \\sum_{k=0}^{n} \\binom{n}{k} a^{n-k} b^k",
        "\\det(A) = \\sum_{\\sigma \\in S_n} \\text{sgn}(\\sigma) \\prod_{i=1}^n a_{i,\\sigma(i)}",
    ],
    "colors": [
        "\\color{red}{x}",
        "\\color{blue}{y}",
        "\\textcolor{green}{z}",
        "\\colorbox{yellow}{text}",
    ],
    "spacing_and_phantoms": [
        "a \\hspace{1em} b",
        "a \\kern{1em} b",
        "a \\phantom{b} c",
        "a \\hphantom{b} c",
        "a \\vphantom{b} c",
    ],
    "sizing": [
        "\\tiny x",
        "\\scriptsize x",
        "\\footnotesize x",
        "\\small x",
        "\\normalsize x",
        "\\large x",
        "\\Large x",
        "\\LARGE x",
        "\\huge x",
        "\\Huge x",
    ],
}

# Invalid equations that should FAIL KaTeX validation
INVALID_EQUATIONS = {
    "unbalanced_braces": [
        "{a",
        "a}",
        "\\frac{a}{b",
        "\\frac{a}b}",
        "{{a}",
        "{a}}",
    ],
    "unknown_commands": [
        "\\notacommand",
        "\\fakefunction{x}",
        "\\xyz123",
        "\\unknownGreek",
    ],
    "malformed_commands": [
        "\\frac{a}",  # Missing second argument
        "\\sqrt[",  # Incomplete optional argument
        "\\left(",  # Missing \\right
        "\\begin{matrix}",  # Missing \\end
        "\\end{matrix}",  # Missing \\begin
        "\\begin{matrix} a \\end{pmatrix}",  # Mismatched environment
    ],
    "invalid_syntax": [
        # Note: KaTeX is actually lenient about many "invalid" constructs:
        # - "^2" is valid (renders as superscript 2)
        # - "_i" is valid (renders as subscript i)
        # - "& a" produces error only outside environments
        "\\frac",  # Command without arguments
        "\\sqrt",  # Command without argument
    ],
    # Note: KaTeX accepts empty/whitespace-only strings (produces empty output)
    # So we don't include them in INVALID_EQUATIONS
}

# Edge cases that may or may not be valid depending on context
EDGE_CASES = [
    # These might pass or fail depending on strict mode
    "x^",  # Trailing superscript
    "x_",  # Trailing subscript
    "\\left( x",  # \\left without matching \\right
    "x \\right)",  # \\right without matching \\left
    # Unicode that might need escaping
    "α + β",  # Raw Greek
    "x × y",  # Unicode multiply
]


def get_all_valid_equations() -> list[str]:
    """Get all valid test equations as a flat list."""
    equations = []
    for category_equations in VALID_EQUATIONS.values():
        equations.extend(category_equations)
    return equations


def get_all_invalid_equations() -> list[str]:
    """Get all invalid test equations as a flat list."""
    equations = []
    for category_equations in INVALID_EQUATIONS.values():
        equations.extend(category_equations)
    return equations


def get_equations_by_category(category: str) -> list[str]:
    """Get equations from a specific category."""
    return VALID_EQUATIONS.get(category, [])
