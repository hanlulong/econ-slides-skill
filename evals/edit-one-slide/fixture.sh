#!/usr/bin/env bash
# Writes the author's deck into the empty workspace. The study is invented.
set -euo pipefail
cat > talk.tex <<'TEX'
\documentclass[aspectratio=169,11pt]{beamer}
\usepackage{booktabs}
\title{Longer Shop Hours and Local Jobs}\author{A. Author}\date{}
\begin{document}
\begin{frame}\titlepage\end{frame}
\begin{frame}{Do longer opening hours create jobs?}
  \begin{itemize}
    \item Many towns let shops choose their hours after 2004
    \item[$\Rightarrow$] The timing tells us how staff respond to hours
  \end{itemize}
\end{frame}
% \begin{frame}{Parked: hours by sector}  keep this for the seminar version
%   Food shops open longest.
% \end{frame}
\begin{frame}{The estimated effect of longer shop opening hours on local employment is about 1.8 percent}
  \centering
  \begin{tabular}{lcc}
    \toprule & (1) & (2) \\ \midrule
    Longer hours & 1.8 & 1.6 \\ & (0.5) & (0.5) \\ \bottomrule
  \end{tabular}

  \medskip Jobs rise with or without town trends
\end{frame}
\begin{frame}{Conclusion}
  \begin{itemize}
    \item Longer hours raise local jobs by 1.8 percent
    \item The gain builds up slowly, because hiring takes time
  \end{itemize}
\end{frame}
\end{document}
TEX
