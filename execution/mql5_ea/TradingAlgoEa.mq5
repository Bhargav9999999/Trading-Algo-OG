//+------------------------------------------------------------------+
//| TradingAlgoEA.mq5                                                |
//| Listens on a named pipe for JSON order commands from Python.     |
//| Compile in MetaEditor and attach to a chart.                     |
//+------------------------------------------------------------------+
#property version   "1.00"
#property strict

input string  InpPipeName    = "TradingAlgoPipe";
input int     InpMagicNumber = 20261209;

int pipe_handle = INVALID_HANDLE;

int OnInit()
{
   pipe_handle = FileOpen(InpPipeName,
                          FILE_READ|FILE_WRITE|FILE_BIN|FILE_NAMEDPIPE);
   if(pipe_handle == INVALID_HANDLE)
   {
      Print("Failed to open named pipe: ", GetLastError());
      return(INIT_FAILED);
   }
   Print("EA ready. Pipe: ", InpPipeName);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   if(pipe_handle != INVALID_HANDLE)
      FileClose(pipe_handle);
}

void OnTimer()
{
   if(pipe_handle == INVALID_HANDLE) return;

   // Non-blocking read of one command line
   string cmd = "";
   uchar  ch;
   while(FileReadStruct(pipe_handle, ch) == sizeof(uchar))
   {
      if(ch == '\n') break;
      cmd += CharToString(ch);
   }
   if(StringLen(cmd) < 5) return;

   ProcessCommand(cmd);
}

void ProcessCommand(string json)
{
   // Minimal parsing: expect keys symbol, action, volume, sl, tp
   string symbol = JsonGet(json, "symbol");
   string action = JsonGet(json, "action");   // BUY | SELL | CLOSE
   double volume = StringToDouble(JsonGet(json, "volume"));
   double sl     = StringToDouble(JsonGet(json, "sl"));
   double tp     = StringToDouble(JsonGet(json, "tp"));

   if(action == "BUY" || action == "SELL")
      ExecuteMarket(symbol, action, volume, sl, tp);
   else if(action == "CLOSE")
      CloseAll(symbol);
}

void ExecuteMarket(string symbol, string action, double volume,
                   double sl, double tp)
{
   MqlTradeRequest  req;
   MqlTradeResult   res;
   ZeroMemory(req);
   ZeroMemory(res);

   req.action       = TRADE_ACTION_DEAL;
   req.symbol       = symbol;
   req.volume       = volume;
   req.deviation    = 20;
   req.magic        = InpMagicNumber;
   req.type_filling = ORDER_FILLING_IOC;

   if(action == "BUY")
   {
      req.type  = ORDER_TYPE_BUY;
      req.price = SymbolInfoDouble(symbol, SYMBOL_ASK);
   }
   else
   {
      req.type  = ORDER_TYPE_SELL;
      req.price = SymbolInfoDouble(symbol, SYMBOL_BID);
   }
   req.sl = sl;
   req.tp = tp;

   if(!OrderSend(req, res))
      Print("OrderSend failed: ", GetLastError(), " retcode=", res.retcode);
}

void CloseAll(string symbol)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(PositionGetString(POSITION_SYMBOL) != symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;

      MqlTradeRequest req; MqlTradeResult res;
      ZeroMemory(req); ZeroMemory(res);
      req.action   = TRADE_ACTION_DEAL;
      req.position = ticket;
      req.symbol   = symbol;
      req.volume   = PositionGetDouble(POSITION_VOLUME);
      req.deviation = 20;
      req.magic    = InpMagicNumber;
      req.type_filling = ORDER_FILLING_IOC;
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY)
      { req.type = ORDER_TYPE_SELL;
        req.price = SymbolInfoDouble(symbol, SYMBOL_BID); }
      else
      { req.type = ORDER_TYPE_BUY;
        req.price = SymbolInfoDouble(symbol, SYMBOL_ASK); }
      OrderSend(req, res);
   }
}

string JsonGet(string json, string key)
{
   string pat = "\"" + key + "\":";
   int pos = StringFind(json, pat);
   if(pos < 0) return "";
   pos += StringLen(pat);
   while(pos < StringLen(json) &&
         (StringGetCharacter(json, pos) == ' ' ||
          StringGetCharacter(json, pos) == '"')) pos++;
   int end = pos;
   while(end < StringLen(json) &&
         StringGetCharacter(json, end) != '"' &&
         StringGetCharacter(json, end) != ',' &&
         StringGetCharacter(json, end) != '}') end++;
   return StringSubstr(json, pos, end - pos);
}