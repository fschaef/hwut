// SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
// _____________________________________________________________________________
//
// PURPOSE: HWUCON parser -- see 'hwucon.hpp'.
// _____________________________________________________________________________
#include "hwucon.hpp"

#include <cstdlib>
#include <cstring>
#include <iterator>
#include <stdexcept>

using namespace hwucon::c;

namespace hwucon {

namespace {

Position of(c::HwuconPosition p) { return Position{ p.line, p.column }; }

void
scalar_required(const c::HwuconNode* node, c::HwuconValueKind kind, const char* what)
/* RETURN: nothing where 'node' is a scalar of 'kind'; throws
 *         std::invalid_argument naming 'what' was asked of it else.       */
{
    if( node->kind != HWUCON_SCALAR || node->value_kind != kind )
        throw std::invalid_argument(std::string("hwucon: not a scalar of the kind '") + what + "'");
}

} // namespace

std::string
Position::to_string() const
/* RETURN: 'line:column'.                                                   */
{ return std::to_string(line) + ":" + std::to_string(column); }

std::string
ParseFault::to_string() const
/* RETURN: 'file:line:column: KIND: message'; 'file: READING: message' for a
 *         reading that cannot be -- it stands at no place.                 */
{
    if( kind == E_ParseFault::READING ) return file + ": READING: " + message;
    return file + ":" + position.to_string() + ": " + (kind == E_ParseFault::SYNTAX ? "SYNTAX" : "REFUSED") + ": " + message;
}

Node::Kind
Node::kind() const
/* RETURN: SCALAR, LIST or OBJECT -- what the node is.                      */
{ return node_->kind == HWUCON_OBJECT ? OBJECT : node_->kind == HWUCON_LIST ? LIST : SCALAR; }

Position
Node::position() const
/* RETURN: where the node begins in its file.                               */
{ return of(node_->position); }

std::string
Node::type_name() const
/* RETURN: the name Python's 'type(value).__name__' gives a scalar's value:
 *         'str', 'int', 'float', 'bool', 'NoneType'.                       */
{ return HwuconNode_type_name(node_); }

std::string
Node::value_repr() const
/* RETURN: the scalar's value as Python's '%r' prints it.                   */
{
    size_t      n = 64 + (node_->value_kind == HWUCON_STR ? 4 * std::strlen(node_->value.s) : 0);
    std::string buffer(n, '\0');
    return HwuconNode_value_repr(node_, &buffer[0], n);
}

bool Node::is_null() const
/* RETURN: true where the node is a scalar whose value is nothing (None).   */
{ return node_->kind == HWUCON_SCALAR && node_->value_kind == HWUCON_NULL; }

bool Node::as_bool() const
/* RETURN: the boolean value; std::invalid_argument where it is none.       */
{ scalar_required(node_, HWUCON_BOOL, "bool"); return node_->value.b != 0; }

std::optional<unsigned long long> Node::as_unsigned64() const
/* RETURN: the unsigned reading of the integer -- its 64-bit pattern;
 *         std::nullopt where the scalar is no integer.                     */
{
    if( node_->kind != c::HWUCON_SCALAR || node_->value_kind != c::HWUCON_INT ) return std::nullopt;
    return c::Hwucon_as_unsigned64(node_->value.i);
}

long long Node::as_int() const
/* RETURN: the integer value; std::invalid_argument where it is none.       */
{ scalar_required(node_, HWUCON_INT, "int"); return node_->value.i; }

double Node::as_float() const
/* RETURN: the float value; std::invalid_argument where it is none.         */
{ scalar_required(node_, HWUCON_FLOAT, "float"); return node_->value.f; }

std::string Node::as_str() const
/* RETURN: the string value; std::invalid_argument where it is none.        */
{ scalar_required(node_, HWUCON_STR, "str"); return node_->value.s; }

std::vector<Node>
Node::item_list() const
/* RETURN: the items of a list, in order; empty for any other node.         */
{
    std::vector<Node> result;
    if( node_->kind == HWUCON_LIST )
        for(size_t i = 0; i < node_->item_n; ++i) result.push_back(Node(root_, node_->item[i]));
    return result;
}

std::vector<Entry>
Node::entry_list() const
/* RETURN: the entries of an object, in written order; empty for any other
 *         node.                                                            */
{
    std::vector<Entry> result;
    if( node_->kind == HWUCON_OBJECT )
        for(size_t i = 0; i < node_->entry_n; ++i)
            result.push_back(Entry{ node_->entry[i].key, of(node_->entry[i].key_position),
                                    Node(root_, node_->entry[i].node) });
    return result;
}

std::optional<Entry>
Node::get(const std::string& key) const
/* RETURN: the entry named 'key' of an object; nullopt, no such entry (or
 *         the node is no object).                                         */
{
    if( node_->kind != HWUCON_OBJECT ) return std::nullopt;
    const c::HwuconEntry* e = HwuconNode_get(const_cast<c::HwuconNode*>(node_), key.c_str());
    if( ! e ) return std::nullopt;
    return Entry{ e->key, of(e->key_position), Node(root_, e->node) };
}

std::vector<std::string>
Node::keys() const
/* RETURN: the keys of an object in written order; empty for another node. */
{
    std::vector<std::string> result;
    for(const Entry& e : entry_list()) result.push_back(e.key);
    return result;
}

std::vector<std::string>
Node::variants() const
/* RETURN: the variants declared, in the order declared; empty for a node
 *         that is no document and no symbol table, or where none is.       */
{ return std::vector<std::string>(node_->variant, node_->variant + node_->variant_n); }

std::pair<Node, std::vector<ParseFault>>
parse(std::string_view text, const std::string& file, const Reading& reading)
/* RETURN: [0] the document, an OBJECT -- every entry of the outermost
 *             level; possibly empty;
 *         [1] every fault found, in the order found; empty on a clean
 *             parse. 'file' names the file in the faults.
 *         THE DOCUMENT IS EMPTY where the reading did not reach the text's
 *         end: the bytes are no text, 'reading' names variants no text can
 *         be read for (one fault of the kind READING), or the room for
 *         faults is full.                                                  */
{
    std::vector<const char*>          variant;
    std::vector<const c::HwuconNode*>  given;
    c::HwuconFaultList                c_fault;
    c::HwuconNameList                 triggered, seen;
    c::HwuconReading                  c_reading;
    for(const auto& v : reading.variant_set) variant.push_back(v.c_str());
    for(const auto& g : reading.given)       given.push_back(g.node_);
    HwuconFaultList_init(&c_fault); HwuconNameList_init(&triggered); HwuconNameList_init(&seen);
    c_reading.variant   = variant.data(); c_reading.variant_n = variant.size();
    c_reading.given     = given.data();   c_reading.given_n   = given.size();
    c_reading.triggered = &triggered;     c_reading.seen      = &seen;
    c_reading.fault_max = reading.fault_max; c_reading.allocator = nullptr;
    std::shared_ptr<c::HwuconNode> root(Hwucon_parse(text.data(), text.size(), file.c_str(), &c_fault, &c_reading),
                                      HwuconNode_free);
    std::vector<ParseFault> fault_list;
    for(size_t i = 0; i < c_fault.n; ++i) {
        const c::HwuconFault& f = c_fault.fault[i];
        fault_list.push_back(ParseFault{ f.kind == c::HWUCON_SYNTAX  ? E_ParseFault::SYNTAX
                                         : f.kind == c::HWUCON_REFUSED ? E_ParseFault::REFUSED : E_ParseFault::READING,
                                         file, of(f.position), f.message });
    }
    if( reading.triggered ) reading.triggered->insert(triggered.name, triggered.name + triggered.n);
    if( reading.seen )      reading.seen->insert(seen.name, seen.name + seen.n);
    HwuconFaultList_free(&c_fault); HwuconNameList_free(&triggered); HwuconNameList_free(&seen);
    const c::HwuconNode* top = root.get();
    return { Node(std::move(root), top), std::move(fault_list) };
}

std::pair<Node, std::vector<ParseFault>>
parse(std::istream& stream, const std::string& file, const Reading& reading)
/* RETURN: as 'parse' of a text: of what 'stream' holds from where it stands
 *         to its end. Open a file for bytes ('std::ios::binary'): the line
 *         ends are the parser's to read.                                   */
{
    std::string text((std::istreambuf_iterator<char>(stream)), std::istreambuf_iterator<char>());
    return parse(std::string_view(text), file, reading);
}

std::optional<Node>
givens(const Node& document)
/* RETURN: the SYMBOL TABLE of the text (README H-75): the keys of its
 *         outermost 'given { }' block and the variants it declares, for
 *         'Reading::given' of another parse; std::nullopt, the text states
 *         no 'given' block and declares no variant.                        */
{
    std::shared_ptr<c::HwuconNode> root(Hwucon_givens(document.node_), HwuconNode_free);
    if( ! root ) return std::nullopt;
    const c::HwuconNode* top = root.get();
    return Node(std::move(root), top);
}

Node
symbol_table(const std::vector<std::pair<std::string, SymbolValue>>& value_list)
/* RETURN: a symbol table of plain values, for 'Reading::given'; every node
 *         of it stands at 1:1.                                             */
{
    std::shared_ptr<c::HwuconNode> root(Hwucon_symbol_table(), HwuconNode_free);
    for(const auto& [key, value] : value_list) switch( value.kind ) {
        case HWUCON_STR:  Hwucon_symbol_str(root.get(), key.c_str(), value.s.c_str()); break;
        case HWUCON_INT:  Hwucon_symbol_int(root.get(), key.c_str(), value.i);         break;
        case HWUCON_FLOAT: Hwucon_symbol_float(root.get(), key.c_str(), value.f);       break;
        default:          Hwucon_symbol_bool(root.get(), key.c_str(), value.b);        break;
    }
    const c::HwuconNode* top = root.get();
    return Node(std::move(root), top);
}

std::string
cleandoc(const std::string& text)
/* RETURN: 'text' laid out as Python 3.13's 'inspect.cleandoc': tabs
 *         expanded, the indentation common to the lines after the first
 *         removed, the first line's leading blanks removed, empty lines at
 *         both ends dropped.                                               */
{
    char*       c_text = Hwucon_cleandoc(text.c_str());
    std::string result(c_text);
    std::free(c_text);
    return result;
}

} // namespace hwucon
