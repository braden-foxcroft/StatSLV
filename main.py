#! /usr/bin/python3

from parser import parse,error,ExitException
from staticAnalysis import deAlias,addMetadata,testExample,showDiscards
from argumentHandling import parseArgs
from collections import defaultdict
from fractions import Fraction
from color import *
import graph
dd = lambda : defaultdict(Frac)
Frac = Fraction

import time
import sys
import os
os.system("") # Turns on ANSI color codes, if needed. Only relevant to a handful of versions of Windows 10, but since my device is one of them, I care.


# Note: pretty much all of this code is human-generated. Files will have a disclaimer if AI was used to write code in that file.

class TimerException(Exception):
    """This occurs when the program runs past the point of timing out."""
    

    def __init__(this,message):
        this.customMessage = message

    def __str__(this): return this.customMessage
    def __repr__(this): return this.customMessage

class Data:
    """Tracks passes, fails, exits, and returns."""
    def __init__(this):
        this._pass = 0
        this._fail = 0
        this._done = 0
        this._returns = dd()
    def doPass(this,odds):
        this._pass += odds
    def doFail(this,odds):
        this._fail += odds
    def doDone(this,odds):
        this._done += odds
    def doReturn(this,value,odds):
        this._returns[value] += odds

class MD:
    """Data about a context: the odds of occuring, and the name of the graph node used for the state."""
    graph = None
    hasGraph = False

    def __init__(this,odds=Fraction(0,1),nodeIds=None):
        this.odds = odds
        if isinstance(odds,str): raise Exception("MD took str for odds")
        if nodeIds == None:
            this.ids = defaultdict(Fraction)
        elif isinstance(nodeIds,str):
            this.ids = defaultdict(Fraction)
            this.ids[nodeIds] = Fraction(1,1)
        else:
            this.ids = nodeIds

    def __add__(this,other):
        if MD.hasGraph:
            newIds = defaultdict(Fraction)
            for node in this.ids:
                newIds[node] += this.ids[node]
            for node in other.ids:
                newIds[node] += other.ids[node]
            return MD(this.odds + other.odds, newIds)
        else:
            return MD(this.odds + other.odds)

    def __iadd__(this,other):
        if MD.hasGraph:
            newIds = this.ids
            for node in other.ids:
                newIds[node] += other.ids[node]
            return MD(this.odds + other.odds, newIds)
        else:
            return MD(this.odds + other.odds)

    def __lt__(this,other):
        return (this.odds,this.ids) < (other.odds,other.ids)

    def fracIds(this,chance):
        """Returns the ids, which each entry multiplied by 'chance'"""
        res = defaultdict(Fraction)
        for i in this.ids:
            res[i] = this.ids[i] * chance
        return res


class Contexts:
    """A collection of variable states and their odds of occuring"""
    def __init__(this):
        this._cons = defaultdict(MD)
    def __iter__(this): return iter([(con,this._cons[con]) for con in this._cons])
    def __iadd__(this,con):
        """Takes a tuple,odds pair. Adds it to the dict."""
        con,md = con # Split into the variable values and the context.
        this._cons[con] += md
        return this
    def __add__(this,other):
        """Joins two sets of contexts"""
        for con,md in other:
            this._cons[con] += md
        return this
    def __repr__(this):
        return repr(this._cons)
    def assign(this,var,val):
        """Creates a new context, assigning the val to the var. Takes the var as an int."""
        c = Contexts()
        for con,md in this:
            c += setVar(con,var,val),md
        return c
    def discard(this,setInts):
        """Takes a set of integer vars to delete. Sets them to 'None'."""
        if setInts == set():
            return this
        c = Contexts()
        for con,md in this:
            for var in setInts:
                con = setVar(con,var,None)
            c += con,md
        return c

gottenInput = []
def doInput(prompt,count):
    fromFile = (not sys.stdin.isatty() and not args.isatty)
    if prompt.endswith(":"):
        prompt = prompt + " "
    elif prompt.endswith(" ") or prompt.endswith("="):
        prompt = prompt # Do nothing
    else:
        prompt = prompt + "\n> "
    if count < len(gottenInput):
        res = gottenInput[count]
        if args.skipInp:
            autoInp = False
        else:
            print(prompt,end="")
            autoInp = True
    elif fromFile and args.skipInp:
        res = input("") # No input text
        gottenInput.append(res)
        autoInp = False
    else:
        res = input(prompt)
        gottenInput.append(res)
        autoInp = fromFile
    if autoInp:
        if args.noGreyFill:
            print("") # End the input line.
        else:
            print(grey(res))
    # Try returning as an int, otherwise a frac, otherwise a str.
    try:
        return int(res)
    except:
        try:
            return Fraction(res)
        except:
            return res



def setVar(con,index,val):
    """Set a context var to a value. Returns a new tuple."""
    if index == None or con[index] == val: return con
    con = list(con)
    con[index] = val
    return tuple(con)

def stringSortKey(s):
        """Turns a string into a (len(str),str) pair, ensuring short strings are before long strings when sorting.
        If the string is an int, float, or fraction, returns the converted value followed by the str."""
        try:
            return Fraction(s),s
        except:
            try:
                return int(s),s
            except:
                    try:
                        return float(s),s
                    except:
                        return len(s),s

untilCheckTime = 0
def checkTimer(timeout):
    """Takes the counter for when to run next (0 to check immediately) and the timeout for when it should expire.
    Returns the counter, updated to the next value.
    If the timeout is reached, it calls a TimerException (custom exception)."""
    if timeout == None: return
    global untilCheckTime
    if untilCheckTime <= 0:
        if time.monotonic() > timeout:
            raise TimerException("This timeout message shouldn't be used for anything\nThe code timed out, though.")
        untilCheckTime = 1000
    untilCheckTime -= 1

def runCommand(args,ast,varLookup,data,conts,autoMark,timeout):
    """Runs an AST Command. takes the AST, a var lookup (staticAnalysis.VarMapping object), a Data object, and a Contexts object.
    Returns a new Contexts, and mutates the data object as needed."""
    if ast.nodeType != "command": raise Exception("Tried to run a non-command!: " + ast.val.raw)
    checkTimer(timeout) # check and set timer for next check.
    if autoMark and ast.markAfter:
        # some commands can't be auto-marked:
        if ast.val in ["print","printa","printc","printr","for","if","return","bychance"]:
            return runCommand(args,ast,varLookup,data,conts,False,timeout)
        # Regular cases: select, input, set (=)
        # Run the command without auto-marking
        conts = runCommand(args,ast,varLookup,data,conts,False,timeout)
        # Auto-mark afterward
        if autoMark == 1:
            # The label is "varname:\nvalue"
            labelLambda = lambda con,odds : ast[0].val.raw + ":\n" + str(doEval(ast[0],con,odds,True))
        elif autoMark == 2:
            # The label is the value of the result of the previous line.
            # for 'select', 'input', and '=', ast[0] is the var name.
            labelLambda = lambda con,odds : str(doEval(ast[0],con,odds,True))
        else: # autoMark == 3
            labelLambda = lambda con,odds : ast[0].val.raw + " = " + str(doEval(ast[0],con,odds,True)) + "\n" + str(odds)
        conts = runMarkCommand(conts,labelLambda,timeout)
        return conts
    if ast.val == "select":
        newConts = Contexts()
        var = ast[0].varId
        expr = ast[1]
        cond = ast[2]
        # For each context, apply the select.
        for con,md in conts:
            checkTimer(timeout)
            # Determine the options for the select
            vals = doEval(expr,con,md.odds,False)
            if not isinstance(vals,tuple):
                error("Error: 'select' statement expression returned non-list.\n"+ast.val.line+"\nError at: "+str(ast.val))
            # Generate the new contexts
            newCons = []
            for val in vals:
                checkTimer(timeout)
                newCons.append(setVar(con,var,val))
            # Filter by validity
            newCons2 = []
            for con in newCons:
                checkTimer(timeout)
                valid = doEval(cond,con,md.odds,False)
                if valid:
                    newCons2.append(con)
            optCount = len(newCons2)
            if optCount == 0:
                error("Error: 'select' statement recieved an empty list of options!\n"+ast.val.line+"\nError at: "+str(ast.val))
            # Save to the final context
            newOdds = md.odds * Frac(1,optCount)
            newMd = MD(newOdds,md.fracIds(Fraction(1,optCount)))
            for con in newCons2:
                checkTimer(timeout)
                newConts += con,newMd
        return newConts.discard(ast.discardsInt)
    elif ast.val == "nop":
        return conts.discard(ast.discardsInt)
    elif ast.val == "pass":
        for con,md in conts:
            data.doPass(md.odds)
            for nodeId in md.ids: MD.graph.nodePass(nodeId)
        return Contexts()
    elif ast.val == "fail":
        for con,md in conts:
            data.doFail(md.odds)
            for nodeId in md.ids: MD.graph.nodeFail(nodeId)
        return Contexts()
    elif ast.val == "done":
        for con,md in conts:
            data.doDone(md.odds)
            for nodeId in md.ids: MD.graph.nodeDone(nodeId)
        return Contexts()
    elif ast.val == "return":
        for con,md in conts:
            checkTimer(timeout)
            res = doEval(ast[0],con,md.odds,True)
            data.doReturn(res,md.odds)
            for nodeId in md.ids: MD.graph.nodeDone(nodeId)
        return Contexts()
    elif ast.val == "for":
        blocks = defaultdict(Contexts) # A dict of block-context pairs. 'None' is the key for otherwise.
        for con,md in conts:
            checkTimer(timeout)
            # Find range
            rng = doEval(ast[1],con,md.odds,False)
            if not isinstance(rng,tuple):
                error("'for' loop expr did not return list:\n"+var.val.line)
            blocks[rng] += con,md
        newConts = Contexts()
        for block in blocks:
            checkTimer(timeout)
            subConts = blocks[block]
            for i in block:
                checkTimer(timeout)
                # Don't assign var if it will just be instantly deleted.
                if ast[0].varId in ast.discardsInt:
                    subConts = subConts.discard(ast.discardsInt)
                else:
                    subConts = subConts.assign(ast[0].varId,i).discard(ast.discardsInt)
                subConts = runBlock(args,ast[2],varLookup,data,subConts,autoMark,timeout)
            newConts = newConts + subConts
        return newConts
    elif ast.val == "bychance":
        newConts = Contexts()
        for con,md in conts:
            checkTimer(timeout)
            valid = doEval(ast[0],con,md.odds,False)
            if not isinstance(valid,int):
                error("Error: 'bychance' statement expression returned non-int.\n"+ast.val.line+"\nError at: "+str(ast.val))
            if valid != 0:
                newConts += con,md
            else:
                for nodeId in md.ids: MD.graph.nodeCancel(nodeId)
        return newConts.discard(ast.discardsInt)
    elif ast.val == "if":
        blocks = defaultdict(Contexts) # A dict of block-context pairs. 'None' is the key for otherwise.
        for con,md in conts:
            checkTimer(timeout)
            i = iter(ast)
            for expr in i:
                block = next(i)
                valid = doEval(expr,con,md.odds,False)
                if valid:
                    blocks[block] += con,md
                    break
            else:
                blocks[None] += con,md
        newConts = Contexts()
        blocksOrdered = [None]
        i = iter(ast)
        for expr in i:
            blocksOrdered.append(next(i))
        for block in blocksOrdered:
            checkTimer(timeout)
            if block not in blocks: continue
            if block == None:
                newConts = newConts + blocks[block].discard(ast.discardsInt)
                continue
            subConts = blocks[block].discard(ast.discardsInt)
            newSubConts = runBlock(args,block,varLookup,data,subConts,autoMark,timeout)
            newConts = newConts + newSubConts
        return newConts
    elif ast.val in ["print","printc","printa","printr"] and args.printn:
        return conts.discard(ast.discardsInt)
    elif ast.val == "printc" or (ast.val == "print" and args.printc):
        # Print each item, tracking count.
        toPrint = []
        for con,md in conts:
            checkTimer(timeout)
            toPrint.append(str(doEval(ast[0],con,md.odds,True)))
        toPrintAgg = defaultdict(int)
        maxLen = 0
        for val in toPrint:
            checkTimer(timeout)
            toPrintAgg[val] += 1
            newLen = len(str(toPrintAgg[val]))
            if newLen > maxLen: maxLen = newLen
        keys = sorted(set(toPrint),key=stringSortKey)
        if keys == [""]:
            print()
        else:
            if args.noAgg:
                toPrint.sort(key=stringSortKey)
                for t in toPrint:
                    checkTimer(timeout)
                    print(t)
            else:
                for key in keys:
                    checkTimer(timeout)
                    print(f"({str(toPrintAgg[key]).rjust(newLen)}x)    " + key)
        return conts.discard(ast.discardsInt)
    elif ast.val == "printr" or (ast.val == "print" and args.printr):
        # Print each item, tracking likelyhood. Use the likelyhood given that the print statement occured, not the absolute likelyhood.
        toPrint = defaultdict(Fraction)
        totalOdds = Fraction(0)
        for con,md in conts:
            checkTimer(timeout)
            toPrint[str(doEval(ast[0],con,md.odds,True))] += md.odds
            totalOdds += md.odds
        keys = sorted(toPrint,key=stringSortKey)
        if keys == [""]:
            print()
        elif args.noAgg:
            for key in keys:
                checkTimer(timeout)
                print(key)
        else:
            maxLen = 0
            for key in keys:
                checkTimer(timeout)
                maxLen = max(maxLen, len(str(toPrint[key] / totalOdds)))
            for key in keys:
                checkTimer(timeout)
                print(f"({str(toPrint[key] / totalOdds).rjust(maxLen)})    {key}")
        return conts.discard(ast.discardsInt)
    elif ast.val == "printa" or ast.val == "print":
        # Print each item, tracking the absolute probability of the print occurring at this moment in time.
        toPrint = defaultdict(Fraction)
        for con,md in conts:
            toPrint[str(doEval(ast[0],con,md.odds,True))] += md.odds
        keys = sorted(toPrint,key=stringSortKey)
        if keys == [""]:
            print()
        elif args.noAgg:
            for key in keys:
                print(key)
        else:
            maxLen = 0
            for key in keys:
                maxLen = max(maxLen, len(str(toPrint[key])))
            for key in keys:
                checkTimer(timeout)
                print(f"({str(toPrint[key]).rjust(maxLen)})    {key}")
        return conts.discard(ast.discardsInt)
    elif ast.val == "set":
        newConts = Contexts()
        if ast[0].val == "$":
            error(red("Error:") + " Cannot assign value to '$' variable.")
        for con,md in conts:
            checkTimer(timeout)
            res = doEval(ast[2],con,md.odds,True)
            con = setVar(con,ast[0].varId,res)
            newConts += con,md
        return newConts.discard(ast.discardsInt)
    elif ast.val == "input":
        if args.printn:
            error(red("Error:") + " input cannot be obtained if the '-printn' flag is used.\n(Input also can't be obtained in the website version of StatSLV.)")
        newConts = Contexts()
        inpCountId = varLookup["~inpCount~"]
        allDisps = defaultdict(list)
        for con,md in conts:
            checkTimer(timeout)
            toDisp = doEval(ast[1],con,md.odds,True)
            inpCount = con[inpCountId]
            allDisps[(toDisp,inpCount)].append((setVar(con,inpCountId,con[inpCountId]+1),md))
        keys = sorted(allDisps)
        for toDisp,inpCount in keys:
            checkTimer(timeout)
            res = doInput(toDisp,inpCount)
            for con,md in allDisps[toDisp,inpCount]:
                newConts += setVar(con,ast[0].varId,res),md
        return newConts
    elif ast.val == "!":
        # LabelLambda is the lambda function to make the label for each new node.
        labelLambda = lambda con,odds : str(doEval(ast[0],con,odds,True))
        return runMarkCommand(conts,labelLambda,timeout)
    else:
        error(f"error in runCommand: unknown command: {orange(ast.val.val)}")
    error(f"No return value for runCommand: {orange(ast.val.val)}")


def runMarkCommand(conts,labelLambda,timeout):
    """Add a new row of nodes for the paths which run this command.
    Takes:
        conts - existing context
        labelLambda - a lambda function to generate the label. It should take a single context and odds."""
    newConts = Contexts()
    for con,md in conts:
        checkTimer(timeout)
        odds = md.odds
        oldIds = md.ids
        label = labelLambda(con,odds)
        newId = MD.graph.newNode(label,odds)
        for oldId in oldIds:
            checkTimer(timeout)
            MD.graph.addEdge(oldId, newId, oldIds[oldId])
        newConts += con,MD(odds,newId)
    return newConts


def runBlock(args,ast,varLookup,data,conts,autoMark,timeout):
    """Runs an AST block or program. Takes the AST, a var lookup (staticAnalysis.VarMapping object), a Data object, and a Contexts object.
    Returns a new Contexts, and mutates the data object as needed."""
    for command in ast:
        conts = runCommand(args,command,varLookup,data,conts,autoMark,timeout)
    return conts

class TypeChecker:
    """A context manager which catches type errors from expressions and shows a nicer error instead"""

    def __init__(this,firstVal,op,secondVal):
        """Takes a value, a str operator, and another value. Used in the error message."""
        this.firstVal = firstVal
        this.op = op
        this.secondVal = secondVal


    def __enter__(this):
        return this
    def __exit__(this,a,b,c):
        if a == None: return
        if a != TypeError: return
        error(red("Error") + f": unsupported types for operation:\n\t{shortRepr(this.firstVal)} {this.op} {shortRepr(this.secondVal)}:\n{str(b).replace("tuple","list")}")
        return True # Does not run

def shortRepr(val):
    if isinstance(val, int): return col_int(str(val))
    if isinstance(val,Fraction): return col_int("approximately " + str(float(val)))
    if isinstance(val,tuple):
        end = "]"
        if len(val) > 5:
            val = val[:5]
            end = ", " + grey("...") + "]"
        res = "["
        for v in val:
            r = shortRepr(v)
            res += r + ", "
        if len(val): res = res[:-2]
        res = res + end
        return res
    if isinstance(val,str):
        if len(val) > 18:
            return col_str("\"" + val[:18] + grey("...") + "\"")
        return col_str("\"" + val + "\"")
    if val == None:
        return col_keyword("None")
    error(f"shortRepr(...) recieved unexpected type: {type(val)}")



def doEval(ast,cont,odds,allowNull):
    """Takes:
        an expression AST,
        a variable context,
        whether the result may be None
    evaluates the expression using the context for variable values.
    Returns the expression result."""
    if ast.nodeType == "expr":
        res = doEval(ast[0],cont,odds,allowNull)
        return res
    if ast.nodeType == "opB":
        if ast.val == "or":
            res = doEval(ast[0],cont,odds,allowNull)
            if res: return res
            return doEval(ast[1],cont,odds,allowNull)
        if ast.val == "and":
            res = doEval(ast[0],cont,odds,allowNull)
            if not res: return res
            return doEval(ast[1],cont,odds,allowNull)
        if ast.val in ["==","!="]:
            r1 = doEval(ast[0],cont,odds,True)
            r2 = doEval(ast[1],cont,odds,True)
            if ast.val == "==": return int(r1 == r2)
            if ast.val == "!=": return int(r1 != r2)
        if ast.val == ",":
            r1 = doEval(ast[0],cont,odds,True)
            r2 = doEval(ast[1],cont,odds,True)
            if not isinstance(r1,tuple): r1 = (r1,)
            if not isinstance(r2,tuple): r2 = (r2,)
            return r1 + r2
        if ast.val == "in":
            r1 = doEval(ast[0],cont,odds,True)
            r2 = doEval(ast[1],cont,odds,False)
            if not isinstance(r2,tuple):
                error(f"'in' operator recieved non-list input on right:\n"+ast.val.line)
            return int(r1 in r2)
        r1 = doEval(ast[0],cont,odds,False)
        r2 = doEval(ast[1],cont,odds,False)
        if ast.val == "+":
            if isinstance(r1,str) or isinstance(r2,str):
                r1,r2 = str(r1),str(r2)
            elif isinstance(r1,tuple) and not isinstance(r2,tuple):
                r2 = (r2,)
            elif isinstance(r2,tuple) and not isinstance(r1,tuple):
                r1 = (r1,)
            with TypeChecker(r1,"+",r2): return r1 + r2
        if ast.val == "-":
            if isinstance(r1,tuple):
                if not isinstance(r2,tuple): r2 = (r2,)
                return listSub(r1,r2)
            with TypeChecker(r1,"-",r2): return r1 - r2
        if ast.val == "*":
            with TypeChecker(r1,"*",r2): return r1 * r2
        if ast.val == "//":
            with TypeChecker(r1,"//",r2): return r1 // r2
        if ast.val == "/":
            with TypeChecker(r1,"/",r2): return Frac(r1,r2)
        if ast.val == "%":
            with TypeChecker(r1,"%",r2): return r1 % r2
        if ast.val == "to":
            if not isinstance(r1,int):
                error(f"'to' operator recieved non-int input:\n"+ast.val.line)
            if not isinstance(r2,int):
                error(f"'to' operator recieved non-int input:\n"+ast.val.line)
            return tuple(range(r1,r2+1))
        if ast.val == "<=":
            with TypeChecker(r1,"<=",r2): return int(r1 <= r2)
        if ast.val == ">=":
            with TypeChecker(r1,">=",r2): return int(r1 >= r2)
        if ast.val == "<":
            with TypeChecker(r1,"<",r2): return int(r1 < r2)
        if ast.val == ">":
            with TypeChecker(r1,">",r2): return int(r1 > r2)
        if ast.val == ".":
            if not isinstance(r1,Frac) and not isinstance(r1,int):
                error(f"'.' operator recieved non-numeric input on left:\n"+ast.val.line)
            if not isinstance(r2,int):
                error(f"'.' operator recieved non-int input on right:\n"+ast.val.line)
            return str(round(float(r1),r2))
    if ast.nodeType == "opU":
        if ast.val == "-":
            res = doEval(ast[0],cont,odds,False)
            if not isNumber(res):
                error(red("Error") + f": Cannot apply '-' to non-number: {shortRepr(res)}")
            return -res
        if ast.val == "not": return int(not doEval(ast[0],cont,odds,True))
        if ast.val == "sorted":
            r1 = doEval(ast[0],cont,odds,False)
            if not isinstance(r1,tuple):
                error(f"'sorted' function recieved non-list input:\n"+ast.val.line)
            return tuple(sorted(r1))
    if ast.nodeType == "var":
        if ast.val.raw == "$":
            res = odds
        elif ast.varId == None:
            res = None
        else:
            res = cont[ast.varId]
        if res == None and not allowNull:
            error(f"var \"{str(ast.val.raw)}\" needed a value but was 'None' instead:\n{ast.val.line}")
        return res
    if ast.nodeType == "int": return ast.val.val
    if ast.nodeType == "str": return ast.val.val
    if ast.nodeType == "list": return ast.val.val
    raise Exception(f"Unkown ast node: {ast.nodeType} {ast.val.raw}")

def isNumber(a):
    """Checks if something is an int or Fraction. (a 'number' as defined by StatSLV)"""
    return isinstance(a,int) or isinstance(a,Fraction)

def listSub(a,b):
    """Subtracts one list from another (a - b).
    Removes the items one-by-one"""
    res = []
    b = list(b)
    for i in a:
        if i in b:
            b.remove(i)
            continue
        res.append(i)
    return tuple(res)





def strFrac(res, args,forceNoColor=False):
    """Returns a Fraction as a colored fraction str."""
    if not isinstance(res,Fraction):
        raise Exception(f"strFrac expected a Fraction, got {yellow(type(res))} {red(res)} instead.")
    if args.intAllowed and res.is_integer():
        return col_int(int(res))
    if forceNoColor:
        return str(res.numerator) + "/" + str(res.denominator)
    return col_int(res.numerator) + "/" + col_int(res.denominator)

def floatOrInt(res):
    """Converts a Fraction to a float or int, depending on command-line args and if it is possible to do so."""
    if res.is_integer(): return int(res)
    return float(res)

def padEven(a,b):
    """Adds a ' ' at the start of the shorter string if the strings' oddness/evenness doesn't match.
    Returns both strings."""
    if len(a) % 2 == len(b) % 2:
        return a,b
    if len(a) > len(b):
        a," "+b
    return " "+a,b

def makeNiceFrac(res):
    """Print a Fraction as a multi-line fraction."""
    num = res.numerator
    den = res.denominator
    num = str(num)
    den = str(den)
    num,den = padEven(num,den)
    maxLen = max(len(num),len(den))
    return col_int(num.center(maxLen+4)) +"\n" + "─"*(maxLen+4) + "\n" + col_int(den.center(maxLen+4))
    
    
def makeAgg(res,args):
    """Takes a dict (str -> odds). Converts it into a str line-by-line, with each line having the format:
    (odds) item"""
    keys = list(res)
    keys.sort(key=stringSortKey)
    maxLen = 0
    resStr = ""
    for key in keys:
        maxLen = max(maxLen,len(strFrac(res[key],args,True)))
    for key in keys:
        sf = strFrac(res[key],args,True)
        sfc = strFrac(res[key],args,False)
        if len(sf) < maxLen:
            sfc = sfc + " " * (maxLen - len(sf))
        resStr = lineAppend(resStr,f"({sfc}) {str(key)}")
    return resStr

def lineAppend(st,line,join="\n"):
    """Takes a str and another str, and appends them, using a linebreak if the first str was non-empty. Takes an optional third param for what to join them with, if needed"""
    if st == "": return line
    return st + join + line

def makeResult(res,args):
    """Makes a str representation of the result (Fraction object) using the global 'args' variable to format it correctly.
    May return a multi-line str if multiple argument flags are provided."""
    resStr = ""
    if args.p:
        resStr = lineAppend(resStr,col_int(floatOrInt(res*100))+"%")
    if args.P != None:
        if args.P == 0:
            resStr = lineAppend(resStr,col_int(int(round(floatOrInt(res*100),0)))+"%")
        else:
            resStr = lineAppend(resStr,col_int(round(floatOrInt(res*100),args.P))+"%")
    if args.d:
        resStr = lineAppend(resStr,col_int(floatOrInt(res)))
    if args.D:
        if args.D == 0:
            resStr = lineAppend(resStr,col_int(int(round(floatOrInt(res),0))))
        else:
            resStr = lineAppend(resStr,col_int(round(floatOrInt(res),args.D)))
    if args.f:
        resStr = lineAppend(resStr,strFrac(res,args))
    if args.F != None:
        resStr = lineAppend(resStr,strFrac(res.limit_denominator(args.F),args))
    if args.b:
        resStr = lineAppend(resStr,makeNiceFrac(res),"\n\n")
    if args.B != None:
        resStr = lineAppend(resStr,makeNiceFrac(res.limit_denominator(args.B)),"\n\n")
    return resStr


def generateRes(d,args):
    """Takes the Data object, returns a string with the results and bool success.
    An empty str means no result."""
    if list(d._returns) == [""] or list(d._returns) == [None]:
        return "",True
    elif d._returns:
        if d._done or d._pass or d._fail:
            return "If 'return' is present, pass/fail/done cannot be used!\n(If you want a path to finish without being included in the total, use 'bychance 0' instead.)",False
        returns = d._returns
        allNums = True
        for r in returns:
            if not isinstance(r,int) and not isinstance(r,Fraction):
                allNums = False
        if allNums:
            res = Frac(0)
            odds = Frac(0)
            for val in returns:
                res += returns[val] * val
                odds += returns[val]
            res = res / odds
            return makeResult(res,args),True
        else:
            res = defaultdict(Fraction)
            for key in returns:
                res[(key)] += returns[key]
            return makeAgg(res,args),True
    else:
        resStr = ""
        if d._done != 0:
            if args.graph:
                graphWarning = "\nThe graph will not show this change."
            else:
                graphWarning = ""
            if d._pass and not d._fail:
                if not args.silent:
                    resStr = lineAppend(resStr,f"All {yellow('unmarked')} results marked as {red('fail')}.{graphWarning}")
                d._done,d._fail = Frac(0,1),d._done
            elif d._fail and not d._pass:
                if not args.silent:
                    resStr = lineAppend(resStr,f"All {yellow('unmarked')} results marked as {green('pass')}.{graphWarning}")
                d._done,d._pass = Frac(0,1),d._done
            elif d._fail and d._pass:
                return f"The code mixes the use of {green('pass')}, {red('fail')}, and {yellow('done')}.\n({yellow('done')} is insterted automatically after the final line of the code, to catch any cases where the code doesn't {green('pass')} or {red('fail')} first.)\nPlease make sure that your code always finishes with a {green('pass')} or {red('fail')}!",False
        if d._pass + d._fail == 0:
            if not args.silent: resStr = lineAppend(resStr,green('No result.'))
        else:
            res = Frac(d._pass,d._pass+d._fail)
            resStr = lineAppend(resStr,makeResult(res,args))
        return resStr,True
    raise Exception(f"Reached end of generateRes({d},{args}).\nThis should never happen.")


def runInternal(fileCont,args,toRunWhenGraphStarted=lambda:None):
    """a simplified version of main(), but it is designed to be called from part of a bigger program. It cannot be run multiple times in parallel (due to the use of global vars, most notably MD.graph and MD.hasGraph.
    Takes:
    a file as a str
    system arguments as an args obj
    Optionally, a function to call when it starts rendering the graph"""
    fileS = fileCont

    # No discards. This is used for configuring the AST
    nd = args.DebugNoDiscards

    try:
        graph.doImports()
    except ExitException as e:
        print(e)
        exit(1)
    
    graph.Node.nextFree = 0

    Color.doColor = False # No color for outputs

    ast = parse(fileS)
    ast = deAlias(ast)
    ast,varLookup = addMetadata(ast,nd)
    MD.graph = graph.Graph(False)
    MD.hasGraph = True
    d = Data()
    c = Contexts()
    c += setVar((None,)*len(varLookup),varLookup["~inpCount~"],0),MD(Frac(1,1),"root")
    if args.graphAutoMarkFull:
        autoMark = 3
    elif args.graphAutoMarkSimple:
        autoMark = 2
    elif args.graphAutoMark:
        autoMark = 1
    else:
        # Automark if there are no marks pre-defined.
        marks = ast.filter(lambda node: node.nodeType == "command" and node.val == "!")
        autoMark = int(not marks)

    if args.timeout != None: timeout = time.monotonic() + args.timeout
    else: timeout = None

    contRes = runBlock(args,ast,varLookup,d,c,autoMark,timeout)

    # Generate the results.
    resStr,success = generateRes(d,args)
    if not success: return resStr,None # An error message.

    # Generate the graph
    if args.graph:
        toRunWhenGraphStarted()
        graphRes = makeGraph(args,True)
    else:
        # This value is discarded in the recieving code,
        # but it can't be 'None' since that is the error value.
        graphRes = "No graph requested."


    return resStr, graphRes

def makeGraph(args,outputAsStr=False):

    labelNodes = not args.graphNoLabelNodes and not args.graphNoLabels
    labelEdges = not args.graphNoLabelEdges and not args.graphNoLabels
    brightRed = args.graphBrightRed or args.graphVibrant
    brightGreen = args.graphBrightGreen or args.graphVibrant
    brightBlue = args.graphBrightBlue or args.graphVibrant
    darkGrey = args.graphDarkGrey or args.graphVibrant
    noSingleton = args.graphNoSingleton
    bubbles = args.graphBubbles
    colorEdges = args.graphColorEdges or args.graphVibrant
    colorEdgesDark = args.graphColorEdgesDark
    colorBorders = args.graphColorBorders or args.graphVibrant
    showProgress = args.graphProgress
    showErrors = args.graphShowErrors
    showFile = not args.graphNoShowFile
    return MD.graph.convert(labelNodes,labelEdges,brightRed,brightGreen,brightBlue,darkGrey,noSingleton,bubbles,colorEdges,colorEdgesDark,colorBorders,showProgress,showErrors,showFile,outputAsStr)

def main():
    """This is the function which runs when used as a freestanding command-line compiler/interpreter"""

    args,fileS = parseArgs(sys.argv[1:])
    #print(args)

    if args.graph:
        graph.doImports()

    # No discards. This is used for configuring the AST
    nd = args.DebugNoDiscards

    if args.NoColor or (not sys.stdout.isatty() and not args.isatty):
        Color.doColor = False

    if args.DebugReconstruct:
        print(deAlias(parse(fileS)).reconstruct())
        exit(0)
    if args.DebugStaticAnalysis:
        testExample(fileS,nd)
        exit(0)
    if args.DebugDiscards:
        showDiscards(fileS,nd)
        exit(0)
    if args.DebugAST:
        print(deAlias(parse(fileS)))
        exit(0)


    ast = parse(fileS)
    ast = deAlias(ast)
    ast,varLookup = addMetadata(ast,nd)
    MD.graph = graph.Graph(not args.graph)
    MD.hasGraph = args.graph
    d = Data()
    c = Contexts()
    c += setVar((None,)*len(varLookup),varLookup["~inpCount~"],0),MD(Frac(1,1),"root")
    if args.graph:
        if args.graphAutoMarkFull:
            autoMark = 3
        elif args.graphAutoMarkSimple:
            autoMark = 2
        elif args.graphAutoMark:
            autoMark = 1
        else:
            # Automark if there are no marks pre-defined.
            marks = ast.filter(lambda node: node.nodeType == "command" and node.val == "!")
            autoMark = int(not marks)
    else:
        autoMark = int(False)

    if args.timeout != None: timeout = time.monotonic() + args.timeout
    else: timeout = None
    contRes = runBlock(args,ast,varLookup,d,c,autoMark,timeout)

    resStr,success = generateRes(d,args)
    if not success: error(resStr)
    if resStr != "": print(resStr)


    if args.graph:
        makeGraph(args)



if __name__ == "__main__":
    try:
        main()
    except ExitException as e:
        try:
            import sys
            print(e.customMessage,file=sys.stderr)
        except: # Try again, but print to stdout instead
            print(e.customMessage)
        exit(1)
    except TimerException as e:
        try:
            import sys
            print("Timed out.",file=sys.stderr)
        except: # Try again, but print to stdout instead
            print("Timed out.")
        exit(1)
