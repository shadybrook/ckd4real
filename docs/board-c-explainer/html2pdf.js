// Print the explainer HTML to an A4 PDF with macOS WebKit (no extra installs).
// osascript -l JavaScript html2pdf.js "$PWD/board-c-explainer.html" "$PWD/Board-C-explainer.pdf"
ObjC.import('Cocoa'); ObjC.import('WebKit');
function run(argv) {
  const html = argv[0], pdf = argv[1];
  $.NSApplication.sharedApplication;
  const W = 794, H = 1123;                                   // A4 at 96 px/in
  const wv = $.WebView.alloc.initWithFrameFrameNameGroupName($.NSMakeRect(0, 0, W, H), $(), $());
  wv.preferences.shouldPrintBackgrounds = true;
  wv.mainFrame.loadRequest($.NSURLRequest.requestWithURL($.NSURL.fileURLWithPath(html)));
  const rl = $.NSRunLoop.currentRunLoop;
  let t = 0;
  while ((wv.isLoading || t < 20) && t < 600) { rl.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.1)); t++; }
  const pi = $.NSPrintInfo.sharedPrintInfo.copy;
  pi.paperSize = $.NSMakeSize(595.28, 841.89);
  pi.topMargin = 0; pi.bottomMargin = 0; pi.leftMargin = 0; pi.rightMargin = 0;
  pi.horizontalPagination = 1;                               // fit width
  pi.verticalPagination = 0;                                 // auto
  pi.horizontallyCentered = false; pi.verticallyCentered = false;
  pi.jobDisposition = $.NSPrintSaveJob;
  pi.dictionary.setObjectForKey($.NSURL.fileURLWithPath(pdf), $.NSPrintJobSavingURL);
  const op = $.NSPrintOperation.printOperationWithViewPrintInfo(wv.mainFrame.frameView.documentView, pi);
  op.showsPrintPanel = false; op.showsProgressPanel = false;
  const ok = op.runOperation;
  return ok ? "ok" : "failed";
}
