grammar StratagemDSL;

/*
 * StratagemDSL v0.6 (Petri-net plans)
 *
 * Canonical source model:
 *   World + Initial State + Strategic Intent + Petri-net PlanGraph + Backend Binding
 *
 * The plan is a place/transition net: phases, joins and `place` declarations
 * are places; `transition t: a, b*2, ?c, !d -> e, f` lists input arcs
 * (normal, weighted, read, inhibitor) and output arcs. `a -> b` is the
 * single-arc special case and keeps its v0.2 meaning.
 *
 * This grammar is intentionally NOT PDDL/HDDL-shaped.
 *
 * Naming contract with StratagemDSL.lark (checked by
 * tests/l1_frontend/test_grammar_names.py):
 *   - every parser rule here is a Lark rule with the same name in snake_case
 *     (strategyDecl = strategy_decl, sumExpr = sum_expr), and vice versa;
 *   - where alternatives build different kinds of value, every alternative is
 *     labeled, and the labels are the Lark aliases in PascalCase
 *     (# ForceDecl = -> force_decl);
 *   - the expression chain (expr ... atom) and the pure-choice rules (planNode,
 *     softId, bindingCtor) are unlabeled on both sides.
 */

// 中文注释 [原L27]：一个完整策略文档；ANTLR显式要求EOF，禁止策略后残留非注释输入。
document
    : strategyDecl EOF
    ;

// 中文注释 [原L31]：策略根：名称后依次为必需world、可选initial、必需intent、可选semantics、必需plan、可选binding；顺序固定，构造Strategy。
strategyDecl
    : STRATEGY ID LBRACE
      worldSection
      initialSection?
      intentSection
      semanticsSection?
      planSection
      bindingSection?
      RBRACE
    ;

// -----------------------------------------------------------------------------
// World model
// -----------------------------------------------------------------------------

// 中文注释 [原L46]：世界声明表，可以为空；收集EntityDecl列表，语法层不解析单位/地区实际存在性。
worldSection
    : WORLD LBRACE entityDecl* RBRACE
    ;

// 中文注释 [原L50]：四分支force/asset/region/route分别声明部队/资产/区域/路线；共用可选属性体和可选分号，区别存入EntityDecl.kind。
entityDecl
    : FORCE ID entityBody? SEMI?                # ForceDecl
    | ASSET ID entityBody? SEMI?                # AssetDecl
    | REGION ID entityBody? SEMI?               # RegionDecl
    | ROUTE ID entityBody? SEMI?                # RouteDecl
    ;

// 中文注释 [原L57]：零或多条属性赋值组成属性字典；重复键会被构造器后值覆盖，不在语法层拒绝。
entityBody
    : LBRACE propertyStmt* RBRACE
    ;

// 中文注释 [原L61]：软标识符属性名=属性值;；soft_id允许结构关键字作字段名。
propertyStmt
    : softId ASSIGN propertyValue SEMI
    ;

// A negative value is one token in Lark (PROP_NUMBER); here the predicate
// requires the digits to follow the minus directly, so `- 3` fails in both.
// 中文注释 [原L67]：属性数据而非计算表达式：字符串、正负十进制数、布尔、软名称、递归列表；裸名称与引号字符串最终同为Python str。ANTLR负号邻接谓词与Lark PROP_NUMBER对应。
propertyValue
    : STRING                                    # StrLit
    | INT                                       # NumLit
    | NUMBER                                    # NumLit
    | MINUS INT {$INT.line * 100000 + $INT.pos == $MINUS.line * 100000 + $MINUS.pos + 1}?          # NumLit
    | MINUS NUMBER {$NUMBER.line * 100000 + $NUMBER.pos == $MINUS.line * 100000 + $MINUS.pos + 1}? # NumLit
    | TRUE                                      # TrueLit
    | FALSE                                     # FalseLit
    | softId                                    # NameLit
    | listValue                                 # ListLit
    ;

// Structural keywords that must still be usable as ordinary property/binding
// identifiers (e.g. `initial = false;`, `asset = enemy_home`), since the DSL
// corpus and lowering backend both use these words as plain field names.
// Deliberately excludes TRUE/FALSE/NOT/AND/OR/IMPLIES, which keep their
// operator/literal meaning everywhere.
// 中文注释 [原L84]：严格ID加结构关键字白名单，用于属性名/裸值/命名参数；true/false/not/and/or/implies不在白名单；Lark感叹号保留字面量token。
softId
    : ID
    | STRATEGY | WORLD | INITIAL | INTENT | SEMANTICS | DERIVE | PATTERN
    | PRIMARY | SECONDARY | SUCCESS | FAILURE
    | FORCE | ASSET | REGION | ROUTE
    | PLAN | START | PHASE | JOIN | PURPOSE | ACTORS | FOCUS | ENTRY | DO
    | INVARIANT | EXIT | TERMINAL | TRANSITION | ON | WHEN | PRIORITY
    | ALL | ANY | ATLEAST | SEQUENCE | PARALLEL
    | BINDING | PLACE | CAPACITY | REPEATABLE
    ;

// 中文注释 [原L95]：可为空的属性列表；非空时逗号分隔，不接受尾逗号；元素仍为property_value。
listValue
    : LBRACK (propertyValue (COMMA propertyValue)*)? RBRACK
    ;

// -----------------------------------------------------------------------------
// Initial state + strategic intent
// -----------------------------------------------------------------------------

// 中文注释 [原L103]：初始事实表达式列表，可以为空；转换为Strategy.initial，不等价于运行时动作脚本。
initialSection
    : INITIAL LBRACE exprStmt* RBRACE
    ;

// 中文注释 [原L107]：一条表达式加分号，返回表达式节点。
exprStmt
    : expr SEMI
    ;

// 中文注释 [原L111]：战略意图：可选pattern，必需primary，可选secondary，必需success/failure；固定顺序，合成Intent。
intentSection
    : INTENT LBRACE
      patternStmt?
      primaryStmt
      secondaryStmt?
      successStmt
      failureStmt
      RBRACE
    ;

// 中文注释 [原L121]：pattern名称加分号，或名称加角色绑定块；后者可为空；得到模式名和角色到实体名的字典。
patternStmt
    : PATTERN ID SEMI                                   # PatternSimple
    | PATTERN ID LBRACE patternRoleBinding* RBRACE      # PatternBound
    ;

// 中文注释 [原L126]：模式角色ID=实体ID;；两个ID均为严格名称，类型/角色有效性留给语义层。
patternRoleBinding
    : ID ASSIGN ID SEMI
    ;

// 中文注释 [原L130]：首要目标表达式；语法不强制布尔类型，后续静态语义负责。
primaryStmt
    : PRIMARY expr SEMI
    ;

// 中文注释 [原L134]：可选次要目标表达式，缺省为None。
secondaryStmt
    : SECONDARY expr SEMI
    ;

// 中文注释 [原L138]：成功条件表达式，保存在Intent.success。
successStmt
    : SUCCESS expr SEMI
    ;

// 中文注释 [原L142]：失败条件表达式，保存在Intent.failure。
failureStmt
    : FAILURE expr SEMI
    ;


// 中文注释 [原L147]：零或多个派生事实定义，保存Strategy.derived。
semanticsSection
    : SEMANTICS LBRACE derivedDecl* RBRACE
    ;

// 中文注释 [原L151]：derive名称=表达式;，生成DerivedFact；名称引用、类型、循环由后续检查。
derivedDecl
    : DERIVE ID ASSIGN expr SEMI
    ;

// -----------------------------------------------------------------------------
// Canonical PlanGraph
// -----------------------------------------------------------------------------

// 中文注释 [原L159]：计划网：必需start语句，至少一个phase/join/place，再接零或多条transition；节点与边不能任意交错。
planSection
    : PLAN LBRACE
      startStmt
      planNode+
      transitionDecl*
      RBRACE
    ;

// 中文注释 [原L167]：start名称列表;，允许空列表的语法不代表空启动满足执行要求。
startStmt
    : START nameList SEMI
    ;

// 中文注释 [原L171]：计划节点联合类型Phase/Join/Place；仅选择分支，转换器直接转交子节点。
planNode
    : phaseDecl
    | joinDecl
    | placeDecl
    ;

// 中文注释 [原L177]：带动作的阶段库所：必需purpose；repeatable、actors、focus、entry、do、invariant、exit、terminal均可选且固定顺序；构造Phase。
phaseDecl
    : PHASE ID LBRACE
      purposeStmt
      repeatableStmt?
      actorsStmt?
      focusStmt?
      entryStmt?
      doStmt?
      invariantStmt?
      exitStmt?
      terminalStmt?
      RBRACE
    ;

// 中文注释 [原L191]：说明字符串加分号；phase必需、place可选；不是可执行条件。
purposeStmt
    : PURPOSE STRING SEMI
    ;

// 中文注释 [原L195]：repeatable;设置Phase.repeatable=true；缺省false，表达可再次进入的阶段。
repeatableStmt
    : REPEATABLE SEMI
    ;

// 中文注释 [原L199]：阶段参与者的严格名称列表；保存actors，不在此检查实体种类。
actorsStmt
    : ACTORS nameList SEMI
    ;

// 中文注释 [原L203]：阶段关注对象的严格名称列表；保存focus。
focusStmt
    : FOCUS nameList SEMI
    ;

// 中文注释 [原L207]：阶段入口条件表达式；语法仅保存，不保证后端落实合约。
entryStmt
    : ENTRY expr SEMI
    ;

// 中文注释 [原L211]：do后接动作块；块自身不要求尾分号。
doStmt
    : DO actionBlock
    ;

// 中文注释 [原L215]：阶段不变式表达式；语法支持不意味着所有后端执行。
invariantStmt
    : INVARIANT expr SEMI
    ;

// 中文注释 [原L219]：阶段出口条件表达式；保存为Phase.exit。
exitStmt
    : EXIT expr SEMI
    ;

// 中文注释 [原L223]：terminal终态种类;，将阶段标记为success或failure。
terminalStmt
    : TERMINAL terminalKind SEMI
    ;

// 中文注释 [原L227]：仅success/failure两个分支，转换为相应字符串，不是任意ID。
terminalKind
    : SUCCESS                                   # TerminalSuccess
    | FAILURE                                   # TerminalFailure
    ;

// 中文注释 [原L232]：join名称汇合策略;，生成Join(id, policy, quorum)。
joinDecl
    : JOIN ID joinPolicy SEMI
    ;

// 中文注释 [原L236]：all/any/atleast(INT)三个分支；INT非负但允许0，阈值语义合法性不在文法检查。
joinPolicy
    : ALL                                       # JoinAll
    | ANY                                       # JoinAny
    | ATLEAST LPAREN INT RPAREN                 # JoinAtleast
    ;

// v0.6 token place: no actions, only a marking and an optional bound.
// 中文注释 [原L243]：纯token库所：purpose/initial/capacity均可选且按顺序；无动作；默认tokens=0、capacity=None。
placeDecl
    : PLACE ID LBRACE
      purposeStmt?
      placeTokensStmt?
      capacityStmt?
      RBRACE
    ;

// 中文注释 [原L251]：initial非负整数;指定库所初始token数，与策略initial事实块是不同概念。
placeTokensStmt
    : INITIAL INT SEMI
    ;

// 中文注释 [原L255]：capacity非负整数;指定库所容量；0的合法性由语义层判定。
capacityStmt
    : CAPACITY INT SEMI
    ;

// 中文注释 [原L259]：transition名称:输入弧列表->输出弧列表{可选on、when、do，必需priority INT;}；顺序固定，构造Transition。
transitionDecl
    : TRANSITION ID COLON arcList ARROW arcList LBRACE
      onStmt?
      whenStmt?
      doStmt?
      PRIORITY INT SEMI
      RBRACE
    ;

// 中文注释 [原L268]：至少一条弧，逗号连接；输入/输出都复用此产生式，读弧/抑制弧输出是否合法留给语义层。
arcList
    : arc (COMMA arc)*
    ;

// 中文注释 [原L272]：六分支：普通ID、加权ID*INT、读?ID、加权读?ID*INT、抑制!ID、加权抑制!ID*INT；生成Arc(place,weight,kind)。
arc
    : ID                                        # ArcNormal
    | ID MUL INT                                # ArcWeighted
    | QMARK ID                                  # ArcRead
    | QMARK ID MUL INT                          # ArcReadWeighted
    | BANG ID                                   # ArcInhibit
    | BANG ID MUL INT                           # ArcInhibitWeighted
    ;

// 中文注释 [原L281]：on函数调用;，只能call_expr，不能任意布尔表达式；调用名称是否事件由registry检查。
onStmt
    : ON callExpr SEMI
    ;

// 中文注释 [原L285]：when条件表达式;，转换为Transition.guard。
whenStmt
    : WHEN expr SEMI
    ;

// 中文注释 [原L289]：裸花括号和sequence花括号都生成sequence块；parallel生成parallel块；各块可空，只允许扁平调用列表而非嵌套块。
actionBlock
    : LBRACE actionStmt* RBRACE                 # SequentialBlock
    | SEQUENCE LBRACE actionStmt* RBRACE        # SequentialBlock
    | PARALLEL LBRACE actionStmt* RBRACE        # ParallelBlock
    ;

// 中文注释 [原L295]：函数调用加分号；语法不区分动作API与普通函数，后续检查契约。
actionStmt
    : callExpr SEMI
    ;

// 中文注释 [原L299]：方括号中的零或多个严格ID，逗号分隔，无尾逗号。
nameList
    : LBRACK (ID (COMMA ID)*)? RBRACK
    ;

// -----------------------------------------------------------------------------
// Backend binding
// -----------------------------------------------------------------------------

// 中文注释 [原L307]：binding后端ID{绑定列表}，可为空；得到Strategy.backend及Binding列表。
bindingSection
    : BINDING ID LBRACE bindingStmt* RBRACE
    ;

// 中文注释 [原L311]：严格ID=绑定表达式;，生成Binding(name,value)。
bindingStmt
    : ID ASSIGN bindingExpr SEMI
    ;

// 中文注释 [原L315]：后端构造调用/字符串/正负十进制数/布尔/软名称/递归列表；这不是算术表达式，负数必须与负号相连。
bindingExpr
    : bindingCtor LPAREN bindingArgList? RPAREN # BindingCall
    | STRING                                    # BindingString
    | INT                                       # BindingNumber
    | NUMBER                                    # BindingNumber
    | MINUS INT {$INT.line * 100000 + $INT.pos == $MINUS.line * 100000 + $MINUS.pos + 1}?          # BindingNumber
    | MINUS NUMBER {$NUMBER.line * 100000 + $NUMBER.pos == $MINUS.line * 100000 + $MINUS.pos + 1}? # BindingNumber
    | TRUE                                      # BindingTrue
    | FALSE                                     # BindingFalse
    | softId                                    # BindingName
    | LBRACK (bindingExpr (COMMA bindingExpr)*)? RBRACK # BindingList
    ;

// 中文注释 [原L328]：一或多个绑定参数，逗号分隔；语法不禁止位置参数出现在命名参数之后。
bindingArgList
    : bindingArg (COMMA bindingArg)*
    ;

// 中文注释 [原L332]：soft_id=值生成命名BindingArg；单独值生成name=None的位置参数。
bindingArg
    : softId ASSIGN bindingExpr                 # NamedBindingArg
    | bindingExpr                               # PositionalBindingArg
    ;

// 中文注释 [原L337]：普通ID或特许route关键字作为绑定构造器；Lark感叹号保留关键字token。
bindingCtor
    : ID
    | ROUTE
    ;

// -----------------------------------------------------------------------------
// Expressions
// -----------------------------------------------------------------------------
//
// Layered like the Lark grammar. Comparison operands are sums, so
// `a < b == c` is not a comparison of a comparison.

// 中文注释 [原L349]：表达式入口转交implication；单子节点层会在AST构造时折叠。
expr
    : implication
    ;

// 中文注释 [原L353]：最低优先级implies；右递归使a implies b implies c结合为a implies (b implies c)。
implication
    : orExpr
    | orExpr IMPLIES implication
    ;

// 中文注释 [原L358]：or层，优先级高于implies、低于and；左递归形成左结合BinaryExpr。
orExpr
    : andExpr
    | orExpr OR andExpr
    ;

// 中文注释 [原L363]：and层，优先级高于or、低于比较；左递归形成左结合BinaryExpr。
andExpr
    : comparison
    | andExpr AND comparison
    ;

// 中文注释 [原L368]：可选一次< <= > >= == !=比较；两侧均为sum_expr，禁止未加括号的链式比较。
comparison
    : sumExpr
    | sumExpr op=(LT | LE | GT | GE | EQ | NEQ) sumExpr
    ;

// 中文注释 [原L373]：加减层，低于乘除；左递归，使a-b-c成为(a-b)-c。
sumExpr
    : productExpr
    | sumExpr op=(PLUS | MINUS) productExpr
    ;

// 中文注释 [原L378]：乘除层，高于加减；左递归，使a/b/c成为(a/b)/c。
productExpr
    : unaryExpr
    | productExpr op=(MUL | DIV) unaryExpr
    ;

// 中文注释 [原L383]：递归前缀not和负号，优先于乘除与比较；not a == b实际为(not a)==b，不能误按Python理解。
unaryExpr
    : NOT unaryExpr
    | MINUS unaryExpr
    | atom
    ;

// 中文注释 [原L389]：括号完整表达式/调用/字面量/严格ID；括号不保留节点，ID转NameExpr。
atom
    : LPAREN expr RPAREN
    | callExpr
    | literal
    | ID
    ;

// 中文注释 [原L396]：严格ID(可选实参表)，生成CallExpr；支持零实参，不接受关键字参数和尾逗号。
callExpr
    : ID LPAREN argumentList? RPAREN
    ;

// 中文注释 [原L400]：一或多条完整表达式作实参，可嵌套函数调用。
argumentList
    : expr (COMMA expr)*
    ;

// 中文注释 [原L404]：表达式叶子：字符串、非负数字、true、false；负数在表达式中是UnaryExpr，不是负数字面量。
literal
    : STRING                                    # StringLiteral
    | INT                                       # NumberLiteral
    | NUMBER                                    # NumberLiteral
    | TRUE                                      # TrueLiteral
    | FALSE                                     # FalseLiteral
    ;

// -----------------------------------------------------------------------------
// Lexer
// -----------------------------------------------------------------------------

// 中文注释 [原L416]：精确字面量token 'strategy'；供结构产生式或表达式使用，名称与含义见引用规则。
STRATEGY : 'strategy' ;
// 中文注释 [原L417]：精确字面量token 'world'；供结构产生式或表达式使用，名称与含义见引用规则。
WORLD : 'world' ;
// 中文注释 [原L418]：精确字面量token 'initial'；供结构产生式或表达式使用，名称与含义见引用规则。
INITIAL : 'initial' ;
// 中文注释 [原L419]：精确字面量token 'intent'；供结构产生式或表达式使用，名称与含义见引用规则。
INTENT : 'intent' ;
// 中文注释 [原L420]：精确字面量token 'semantics'；供结构产生式或表达式使用，名称与含义见引用规则。
SEMANTICS : 'semantics' ;
// 中文注释 [原L421]：精确字面量token 'derive'；供结构产生式或表达式使用，名称与含义见引用规则。
DERIVE : 'derive' ;
// 中文注释 [原L422]：精确字面量token 'pattern'；供结构产生式或表达式使用，名称与含义见引用规则。
PATTERN : 'pattern' ;
// 中文注释 [原L423]：精确字面量token 'primary'；供结构产生式或表达式使用，名称与含义见引用规则。
PRIMARY : 'primary' ;
// 中文注释 [原L424]：精确字面量token 'secondary'；供结构产生式或表达式使用，名称与含义见引用规则。
SECONDARY : 'secondary' ;
// 中文注释 [原L425]：精确字面量token 'success'；供结构产生式或表达式使用，名称与含义见引用规则。
SUCCESS : 'success' ;
// 中文注释 [原L426]：精确字面量token 'failure'；供结构产生式或表达式使用，名称与含义见引用规则。
FAILURE : 'failure' ;

// 中文注释 [原L428]：精确字面量token 'force'；供结构产生式或表达式使用，名称与含义见引用规则。
FORCE : 'force' ;
// 中文注释 [原L429]：精确字面量token 'asset'；供结构产生式或表达式使用，名称与含义见引用规则。
ASSET : 'asset' ;
// 中文注释 [原L430]：精确字面量token 'region'；供结构产生式或表达式使用，名称与含义见引用规则。
REGION : 'region' ;
// 中文注释 [原L431]：精确字面量token 'route'；供结构产生式或表达式使用，名称与含义见引用规则。
ROUTE : 'route' ;

// 中文注释 [原L433]：精确字面量token 'plan'；供结构产生式或表达式使用，名称与含义见引用规则。
PLAN : 'plan' ;
// 中文注释 [原L434]：精确字面量token 'start'；供结构产生式或表达式使用，名称与含义见引用规则。
START : 'start' ;
// 中文注释 [原L435]：精确字面量token 'phase'；供结构产生式或表达式使用，名称与含义见引用规则。
PHASE : 'phase' ;
// 中文注释 [原L436]：精确字面量token 'join'；供结构产生式或表达式使用，名称与含义见引用规则。
JOIN : 'join' ;
// 中文注释 [原L437]：精确字面量token 'purpose'；供结构产生式或表达式使用，名称与含义见引用规则。
PURPOSE : 'purpose' ;
// 中文注释 [原L438]：精确字面量token 'actors'；供结构产生式或表达式使用，名称与含义见引用规则。
ACTORS : 'actors' ;
// 中文注释 [原L439]：精确字面量token 'focus'；供结构产生式或表达式使用，名称与含义见引用规则。
FOCUS : 'focus' ;
// 中文注释 [原L440]：精确字面量token 'entry'；供结构产生式或表达式使用，名称与含义见引用规则。
ENTRY : 'entry' ;
// 中文注释 [原L441]：精确字面量token 'do'；供结构产生式或表达式使用，名称与含义见引用规则。
DO : 'do' ;
// 中文注释 [原L442]：精确字面量token 'invariant'；供结构产生式或表达式使用，名称与含义见引用规则。
INVARIANT : 'invariant' ;
// 中文注释 [原L443]：精确字面量token 'exit'；供结构产生式或表达式使用，名称与含义见引用规则。
EXIT : 'exit' ;
// 中文注释 [原L444]：精确字面量token 'terminal'；供结构产生式或表达式使用，名称与含义见引用规则。
TERMINAL : 'terminal' ;
// 中文注释 [原L445]：精确字面量token 'transition'；供结构产生式或表达式使用，名称与含义见引用规则。
TRANSITION : 'transition' ;
// 中文注释 [原L446]：精确字面量token 'on'；供结构产生式或表达式使用，名称与含义见引用规则。
ON : 'on' ;
// 中文注释 [原L447]：精确字面量token 'when'；供结构产生式或表达式使用，名称与含义见引用规则。
WHEN : 'when' ;
// 中文注释 [原L448]：精确字面量token 'priority'；供结构产生式或表达式使用，名称与含义见引用规则。
PRIORITY : 'priority' ;

// 中文注释 [原L450]：精确字面量token 'all'；供结构产生式或表达式使用，名称与含义见引用规则。
ALL : 'all' ;
// 中文注释 [原L451]：精确字面量token 'any'；供结构产生式或表达式使用，名称与含义见引用规则。
ANY : 'any' ;
// 中文注释 [原L452]：精确字面量token 'atleast'；供结构产生式或表达式使用，名称与含义见引用规则。
ATLEAST : 'atleast' ;
// 中文注释 [原L453]：精确字面量token 'sequence'；供结构产生式或表达式使用，名称与含义见引用规则。
SEQUENCE : 'sequence' ;
// 中文注释 [原L454]：精确字面量token 'parallel'；供结构产生式或表达式使用，名称与含义见引用规则。
PARALLEL : 'parallel' ;

// 中文注释 [原L456]：精确字面量token 'binding'；供结构产生式或表达式使用，名称与含义见引用规则。
BINDING : 'binding' ;
// 中文注释 [原L457]：精确字面量token 'place'；供结构产生式或表达式使用，名称与含义见引用规则。
PLACE : 'place' ;
// 中文注释 [原L458]：精确字面量token 'capacity'；供结构产生式或表达式使用，名称与含义见引用规则。
CAPACITY : 'capacity' ;
// 中文注释 [原L459]：精确字面量token 'repeatable'；供结构产生式或表达式使用，名称与含义见引用规则。
REPEATABLE : 'repeatable' ;

// 中文注释 [原L461]：精确字面量token 'true'；供结构产生式或表达式使用，名称与含义见引用规则。
TRUE : 'true' ;
// 中文注释 [原L462]：精确字面量token 'false'；供结构产生式或表达式使用，名称与含义见引用规则。
FALSE : 'false' ;
// 中文注释 [原L463]：精确字面量token 'not'；供结构产生式或表达式使用，名称与含义见引用规则。
NOT : 'not' ;
// 中文注释 [原L464]：精确字面量token 'and'；供结构产生式或表达式使用，名称与含义见引用规则。
AND : 'and' ;
// 中文注释 [原L465]：精确字面量token 'or'；供结构产生式或表达式使用，名称与含义见引用规则。
OR : 'or' ;
// 中文注释 [原L466]：精确字面量token 'implies'；供结构产生式或表达式使用，名称与含义见引用规则。
IMPLIES : 'implies' ;

// 中文注释 [原L468]：精确字面量token '->'；供结构产生式或表达式使用，名称与含义见引用规则。
ARROW : '->' ;
// 中文注释 [原L469]：精确字面量token '?'；供结构产生式或表达式使用，名称与含义见引用规则。
QMARK : '?' ;
// 中文注释 [原L470]：精确字面量token ':'；供结构产生式或表达式使用，名称与含义见引用规则。
COLON : ':' ;
// 中文注释 [原L471]：精确字面量token ';'；供结构产生式或表达式使用，名称与含义见引用规则。
SEMI : ';' ;
// 中文注释 [原L472]：精确字面量token ','；供结构产生式或表达式使用，名称与含义见引用规则。
COMMA : ',' ;
// 中文注释 [原L473]：精确字面量token '='；供结构产生式或表达式使用，名称与含义见引用规则。
ASSIGN : '=' ;

// 中文注释 [原L475]：精确字面量token '=='；供结构产生式或表达式使用，名称与含义见引用规则。
EQ : '==' ;
// 中文注释 [原L476]：精确字面量token '!='；供结构产生式或表达式使用，名称与含义见引用规则。
NEQ : '!=' ;
// 中文注释 [原L477]：精确字面量token '!'；供结构产生式或表达式使用，名称与含义见引用规则。
BANG : '!' ;
// 中文注释 [原L478]：精确字面量token '<='；供结构产生式或表达式使用，名称与含义见引用规则。
LE : '<=' ;
// 中文注释 [原L479]：精确字面量token '>='；供结构产生式或表达式使用，名称与含义见引用规则。
GE : '>=' ;
// 中文注释 [原L480]：精确字面量token '<'；供结构产生式或表达式使用，名称与含义见引用规则。
LT : '<' ;
// 中文注释 [原L481]：精确字面量token '>'；供结构产生式或表达式使用，名称与含义见引用规则。
GT : '>' ;
// 中文注释 [原L482]：精确字面量token '+'；供结构产生式或表达式使用，名称与含义见引用规则。
PLUS : '+' ;
// 中文注释 [原L483]：精确字面量token '-'；供结构产生式或表达式使用，名称与含义见引用规则。
MINUS : '-' ;
// 中文注释 [原L484]：精确字面量token '*'；供结构产生式或表达式使用，名称与含义见引用规则。
MUL : '*' ;
// 中文注释 [原L485]：精确字面量token '/'；供结构产生式或表达式使用，名称与含义见引用规则。
DIV : '/' ;

// 中文注释 [原L487]：精确字面量token '{'；供结构产生式或表达式使用，名称与含义见引用规则。
LBRACE : '{' ;
// 中文注释 [原L488]：精确字面量token '}'；供结构产生式或表达式使用，名称与含义见引用规则。
RBRACE : '}' ;
// 中文注释 [原L489]：精确字面量token '['；供结构产生式或表达式使用，名称与含义见引用规则。
LBRACK : '[' ;
// 中文注释 [原L490]：精确字面量token ']'；供结构产生式或表达式使用，名称与含义见引用规则。
RBRACK : ']' ;
// 中文注释 [原L491]：精确字面量token '('；供结构产生式或表达式使用，名称与含义见引用规则。
LPAREN : '(' ;
// 中文注释 [原L492]：精确字面量token ')'；供结构产生式或表达式使用，名称与含义见引用规则。
RPAREN : ')' ;

// 中文注释 [原L494]：一个或多个ASCII数字，非负整数；允许前导零与0，不自行检查上下限。
INT
    : [0-9]+
    ;

// 中文注释 [原L498]：无符号十进制整数或带小数部分数字；不支持科学记数、前导小数点、尾小数点；ANTLR整数优先成为INT。
NUMBER
    : [0-9]+ ('.' [0-9]+)?
    ;

// 中文注释 [原L502]：双引号字符串，转义必须为JSON允许的集合，排除原始CR/LF；构造器再用json.loads解码。
STRING
    : '"' ( STRING_ESC | ~["\\\r\n] )* '"'
    ;

// 中文注释 [原L506]：字符串转义片段：反斜杠后是引号/反斜杠/斜杠/b/f/n/r/t或u加四个十六进制字符。
fragment STRING_ESC
    : '\\' ( ["\\/bfnrt] | 'u' HEX HEX HEX HEX )
    ;

// 中文注释 [原L510]：单个十六进制字符，仅供Unicode转义片段复用，不独立发token。
fragment HEX
    : [0-9a-fA-F]
    ;

// 中文注释 [原L514]：严格标识符：ASCII字母或下划线开头，后接字母数字下划线；g4靠关键字优先匹配，Lark靠负向前瞻排除关键字。
ID
    : [A-Za-z_] [A-Za-z0-9_]*
    ;

// 中文注释 [原L518]：双斜杠单行注释，遇CR或LF结束并跳过；注意Lark忽略规则仅以LF结束。
COMMENT
    : '//' ~[\r\n]* -> skip
    ;

// 中文注释 [原L522]：非贪婪多行块注释，到首个*/结束；不支持嵌套，跳过。
BLOCK_COMMENT
    : '/*' .*? '*/' -> skip
    ;

// 中文注释 [原L526]：ANTLR跳过空格/TAB/CR/LF；Lark导入的common.WS还接受换页符FF，存在词法边界差异。
WS
    : [ \t\r\n]+ -> skip
    ;
